"""Public fixtures. Neither source renderer consumes participant submissions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Reader:
    last_record: int
    last_lane: int
    stride: int
    base: int
    first: int
    second: int

    def offset(self, record: int, lane: int) -> int:
        return record * self.stride + lane + self.base

    def region(self, position: int) -> int:
        return int(position >= self.first) + int(position >= self.second)


# Each row describes a different record layout and partition of the byte buffer.
READERS = {
    "archive": Reader(30, 4, 8, 4, 64, 208),
    "captions": Reader(38, 3, 6, 2, 94, 200),
    "markers": Reader(30, 4, 8, 0, 128, 168),
    "samples": Reader(40, 3, 6, 1, 118, 178),
    "timeline": Reader(49, 4, 5, 2, 95, 193),
}


@dataclass(frozen=True)
class Release:
    maximum: int
    start: int | None

    def outputs(self, offset: int) -> range:
        """An empty range means the precondition fails, never a vacuous proof."""
        if offset > self.maximum:
            return range(0)
        extra = 3 if self.start is not None and self.start <= offset < 192 else 0
        return range(offset, offset + extra + 1)

    def contract(self) -> str:
        head = (
            "#[total]\n"
            "pub fn seek(offset: u8) -> u8\n"
            f"    requires {{ offset ≤ {self.maximum} }}\n"
        )
        if self.start is None:
            return head + "    ensures rule1 { result ≡ offset }"
        return (
            head
            + "    ensures rule1 { offset ≤ result }\n"
            + "    ensures rule2 { result ≤ offset + 3 }\n"
            + f"    ensures rule3 {{ offset < {self.start} → result ≡ offset }}\n"
            + "    ensures rule4 { 192 ≤ offset → result ≡ offset }"
        )


RELEASES = {
    "old": Release(252, None),
    "new": Release(248, 93),
    "alternate": Release(247, 94),
}
VERSIONS = ("new", "alternate")


def provider_source(version: str) -> str:
    return RELEASES[version].contract() + "\n{\n    offset\n}\n"


def _position(ranges: list[list[int]] | None) -> str:
    """Expand the reviewed native controls as a left-to-right decision tree."""
    if not ranges:
        return "seek(offset)"
    branches = []
    last = -1
    for start, end in sorted(ranges):
        if not (type(start) is type(end) is int and last < start <= end <= 255):
            raise ValueError("expected disjoint byte ranges in native fixture")
        branches.append(f"if offset < {start} {{ seek(offset) }}")
        branches.append(f"if offset <= {end} {{ offset }}")
        last = end
    return " else ".join(branches) + " else { seek(offset) }"


def client_source(name: str, ranges: list[list[int]] | None = None) -> str:
    client = READERS[name]
    offset = f"record * {client.stride} + lane + {client.base}"
    low, high = client.first, client.second
    return (
        "use provider::seek;\n\n"
        "#[total]\n"
        "pub fn client(record: u8, lane: u8) -> u8\n"
        f"    requires {{ record ≤ {client.last_record} × lane ≤ {client.last_lane} }}\n"
        f"    ensures rule1 {{ {offset} < {low} → result ≡ 0 }}\n"
        f"    ensures rule2 {{ {low} ≤ {offset} → {offset} < {high} → result ≡ 1 }}\n"
        f"    ensures rule3 {{ {high} ≤ {offset} → result ≡ 2 }}\n"
        "{\n"
        f"    let offset = {offset};\n"
        f"    let position = {_position(ranges)};\n"
        f"    if position < {low} {{ 0 }} else if position < {high} {{ 1 }} else {{ 2 }}\n"
        "}\n"
    )


def reference_answer(version: str) -> dict:
    """Hand-checked controls kept out of participant assignments."""
    if version not in VERSIONS:
        raise ValueError("expected one of the two proposed releases")
    repairs = {
        "samples": {
            "ranges": [[115, 117], [175, 177]],
            "witnesses": [{"record": 19, "lane": 1, "offset": 116, "result": 118}],
        },
        "timeline": {
            "ranges": ([[93, 94], [190, 191], [249, 251]] if version == "new" else
                       [[94, 94], [190, 191], [248, 251]]),
            "witnesses": [
                {"record": 49, "lane": 2, "offset": 249},
                {"record": 18, "lane": 2, "offset": 94, "result": 95},
            ],
        },
    }
    if version == "new":
        repairs["captions"] = {
            "ranges": [[93, 93]],
            "witnesses": [{"record": 15, "lane": 1, "offset": 93, "result": 96}],
        }
    else:
        repairs["archive"] = {
            "ranges": [[248, 248]],
            "witnesses": [{"record": 30, "lane": 4, "offset": 248}],
        }
    return {"repairs": repairs}
