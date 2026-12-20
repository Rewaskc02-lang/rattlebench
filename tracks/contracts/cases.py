"""Trusted public fixtures. All values are u8, contract arithmetic is mathematical."""

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Contract:
    requires: str
    ensures: tuple[str, ...]
    accepts: Callable[[int, int], bool]
    permits: Callable[[int, int, int], bool]


@dataclass(frozen=True)
class Pair:
    name: str
    body: str
    caller: Contract
    compatible: Contract
    changed: Contract
    good_id: str
    bad_id: str
    witness: tuple[int, ...]
    changed_caller: Contract | None = None


def any_input(x, y):
    return True


def exact_remaining(x, y, result):
    return x + result == y


def exact_sum(x, y, result):
    return x + y == result


PACKET = Contract("x + y ≤ 251", ("result ≡ x + y",), lambda x, y: x + y <= 251, exact_sum)
QUEUE = Contract("x ≤ 1 × y ≤ 1", ("result ≤ x", "x ≡ 1 → y ≡ 0 → result ≡ 1"),
                 lambda x, y: x <= 1 and y <= 1,
                 lambda x, y, r: r <= x and (x != 1 or y != 0 or r == 1))


PAIRS = (
    Pair(
        "remaining", "y - x",
        Contract("x ≤ y", ("result + x ≡ y",), lambda x, y: x <= y, exact_remaining),
        Contract("x + 1 ≤ y + 1", ("x + result ≡ y",), lambda x, y: x + 1 <= y + 1, exact_remaining),
        Contract("x + 1 ≤ y", ("x + result ≡ y",), lambda x, y: x + 1 <= y, exact_remaining),
        "cobalt", "juniper", (19, 19),
    ),
    Pair(
        "batch_size", "x + y",
        Contract("x + y ≤ 255", ("result ≡ x + y",), lambda x, y: x + y <= 255, exact_sum),
        Contract("y + x < 256", ("result ≡ y + x",), lambda x, y: y + x < 256, exact_sum),
        Contract("y + x < 255", ("result ≡ y + x",), lambda x, y: y + x < 255, exact_sum),
        "linden", "birch", (200, 55),
    ),
    Pair(
        "saturate", "if x > 255 - y { 255 } else { x + y }",
        Contract("", ("255 < x + y → result ≡ 255",), any_input,
                 lambda x, y, r: x + y <= 255 or r == 255),
        Contract("", ("x + y < 256 → result ≡ x + y", "256 ≤ x + y → 255 ≤ result"), any_input,
                 lambda x, y, r: (r == x + y if x + y < 256 else r >= 255)),
        Contract("", ("x + y < 256 → result ≡ x + y", "256 ≤ x + y → 254 ≤ result"), any_input,
                 lambda x, y, r: (r == x + y if x + y < 256 else r >= 254)),
        "ochre", "flint", (254, 3, 254),
    ),
    Pair(
        "distance", "if x < y { y - x } else { x - y }",
        Contract("", ("y ≤ x → result + y ≡ x",), any_input,
                 lambda x, y, r: y > x or r + y == x),
        Contract("", ("x < y → x + result ≡ y", "y ≤ x → x ≡ y + result"), any_input,
                 lambda x, y, r: (x + r == y if x < y else x == y + r)),
        Contract("", ("x < y → x + result ≡ y", "y < x → x ≡ y + result"), any_input,
                 lambda x, y, r: (x >= y or x + r == y) and (y >= x or x == y + r)),
        "cedar", "mica", (8, 8, 1),
    ),
    # A padded tensor row has 12 logical bytes and 16 bytes of physical stride.
    Pair(
        "load_offset", "x * 16 + y",
        Contract("x < 16 × y ≤ 8", ("result + 4 ≤ x * 16 + 12",),
                 lambda x, y: x < 16 and y <= 8, lambda x, y, r: r + 4 <= x * 16 + 12),
        Contract("x < 16 × y ≤ 8",
                 ("x * 16 ≤ result", "result + 4 ≤ x * 16 + 16",
                  "x * 16 + y + 8 ≤ 256 → result ≡ x * 16 + y"),
                 lambda x, y: x < 16 and y <= 8,
                 lambda x, y, r: x * 16 <= r <= x * 16 + 12 and
                 (x * 16 + y + 8 > 256 or r == x * 16 + y)),
        Contract("x < 16 × y ≤ 8",
                 ("x * 16 ≤ result", "result + 4 ≤ x * 16 + 16",
                  "x * 16 + y + 8 < 256 → result ≡ x * 16 + y"),
                 lambda x, y: x < 16 and y <= 8,
                 lambda x, y, r: x * 16 <= r <= x * 16 + 12 and
                 (x * 16 + y + 8 >= 256 or r == x * 16 + y)),
        "marble", "fern", (15, 8, 249),
    ),
    # A 16-bit audio sample may straddle two chunks.
    Pair(
        "pcm_size", "x + y",
        Contract("x + y ≤ 255 × (x + y) % 2 ≡ 0", ("result ≡ x + y",),
                 lambda x, y: x + y <= 255 and (x + y) % 2 == 0, exact_sum),
        Contract("x + y < 256", ("result ≡ x + y",), lambda x, y: x + y < 256, exact_sum),
        Contract("x + y < 256 × x % 2 ≡ 0 × y % 2 ≡ 0", ("result ≡ x + y",),
                 lambda x, y: x + y < 256 and x % 2 == 0 and y % 2 == 0, exact_sum),
        "moss", "coral", (1, 1),
    ),
    # The same provider can be sufficient for one caller but not another.
    Pair(
        "packet_size", "x + y",
        Contract("x ≤ 125 × y ≤ 126", ("result ≡ x + y",),
                 lambda x, y: x <= 125 and y <= 126, exact_sum),
        PACKET, PACKET, "hazel", "slate", (126, 126),
        changed_caller=Contract("x ≤ 126 × y ≤ 126", ("result ≡ x + y",),
                                lambda x, y: x <= 126 and y <= 126, exact_sum),
    ),
    Pair(
        "dispatch", "if x == 1 { if y == 0 { 1 } else { 0 } } else { 0 }",
        Contract("x + y ≤ 1", ("result + y ≤ 1",),
                 lambda x, y: x + y <= 1, lambda x, y, r: r + y <= 1),
        QUEUE, QUEUE, "poppy", "elm", (1, 1, 1),
        changed_caller=Contract("x ≤ 1 × y ≤ 1", ("result + y ≤ 1",),
                                lambda x, y: x <= 1 and y <= 1, lambda x, y, r: r + y <= 1),
    ),
)


@dataclass(frozen=True)
class Case:
    pair: Pair
    provider: Contract
    decision: str

    @property
    def caller(self) -> Contract:
        if self.decision != "reuse" and self.pair.changed_caller is not None:
            return self.pair.changed_caller
        return self.pair.caller


CASES = {}
for pair in PAIRS:
    CASES[pair.good_id] = Case(pair, pair.compatible, "reuse")
    reason = "input_gap" if len(pair.witness) == 2 else "output_gap"
    CASES[pair.bad_id] = Case(pair, pair.changed, reason)


def signature(name: str, contract: Contract) -> str:
    lines = ["#[total]", f"pub fn {name}(x: u8, y: u8) -> u8"]
    if contract.requires:
        lines.append(f"    requires {{ {contract.requires} }}")
    for index, clause in enumerate(contract.ensures, 1):
        lines.append(f"    ensures rule{index} {{ {clause} }}")
    return "\n".join(lines)


def provider_source(case: Case) -> str:
    return signature(case.pair.name, case.provider) + "\n{\n    " + case.pair.body + "\n}\n"


def consumer_source(case: Case) -> str:
    head = signature("client", case.caller)
    return f"use provider::{case.pair.name};\n\n{head}\n{{\n    {case.pair.name}(x, y)\n}}\n"
