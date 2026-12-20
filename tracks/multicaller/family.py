"""Trusted inputs and Rattle renderers for the frame-reservation exercise."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Client:
    max_x: int
    max_y: int
    slack: int

    def accepts(self, x: int, y: int) -> bool:
        return 0 <= x <= self.max_x and 0 <= y <= self.max_y

    def permits(self, x: int, y: int, r: int) -> bool:
        return x + y <= r <= x + y + self.slack


CLIENTS = {
    "bulk": Client(128, 124, 1),
    "pooled": Client(127, 124, 1),
    "preview": Client(99, 100, 0),
    "receipt": Client(98, 102, 0),
}


@dataclass(frozen=True)
class Release:
    max_total: int
    exact_below: int

    def contract(self) -> str:
        header = (
            "#[total]\n"
            "pub fn reserve(x: u8, y: u8) -> u8\n"
            f"    requires {{ x + y ≤ {self.max_total} }}\n"
        )
        if self.exact_below > self.max_total:
            return header + "    ensures rule1 { result ≡ x + y }"
        return (
            header
            + "    ensures rule1 { x + y ≤ result }\n"
            + "    ensures rule2 { result ≤ x + y + 1 }\n"
            + f"    ensures rule3 {{ x + y < {self.exact_below} → result ≡ x + y }}"
        )

    def accepts(self, x: int, y: int) -> bool:
        return x + y <= self.max_total

    def outputs(self, x: int, y: int) -> range:
        """Enumerate every allowed byte, including outcomes the body never returns."""
        if not self.accepts(x, y):
            raise ValueError("provider precondition failed")
        total = x + y
        upper = min(255, total + int(total >= self.exact_below))
        return range(total, upper + 1)


RELEASES = {
    "old": Release(255, 256),
    "new": Release(251, 200),
    "alternate": Release(252, 199),
}


def provider_source(version: str) -> str:
    return RELEASES[version].contract() + "\n{\n    x + y\n}\n"


def client_source(name: str, threshold: int | None = None) -> str:
    client = CLIENTS[name]
    if threshold is not None and (type(threshold) is not int or not 0 <= threshold <= 255):
        raise ValueError("threshold must be a byte")
    clauses = (
        "    ensures rule1 { x + y ≤ result }\n"
        "    ensures rule2 { result ≤ x + y + 1 }"
        if client.slack
        else "    ensures rule1 { result ≡ x + y }"
    )
    body = "reserve(x, y)" if threshold is None else (
        f"if x + y >= {threshold} {{ x + y }} else {{ reserve(x, y) }}"
    )
    return (
        "use provider::reserve;\n\n"
        "#[total]\n"
        "pub fn client(x: u8, y: u8) -> u8\n"
        f"    requires {{ x ≤ {client.max_x} × y ≤ {client.max_y} }}\n"
        f"{clauses}\n"
        "{\n"
        f"    {body}\n"
        "}\n"
    )


def reference_answer(version: str = "new") -> dict:
    """A positive CI control. Never export this to the participant."""
    if version == "alternate":
        return {
            "repairs": {
                "preview": {"threshold": 199, "witness": {"x": 99, "y": 100, "result": 200}},
                "receipt": {"threshold": 199, "witness": {"x": 98, "y": 102, "result": 201}},
            }
        }
    if version != "new":
        raise ValueError("expected new or alternate")
    return {
        "repairs": {
            "bulk": {"threshold": 252, "witness": {"x": 128, "y": 124}},
            "receipt": {"threshold": 200, "witness": {"x": 98, "y": 102, "result": 201}},
        }
    }
