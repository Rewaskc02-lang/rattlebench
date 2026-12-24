"""Audit public contract text independently. Run python3 -m tests.contract_text_audit.

This parses the pilot's restricted notation, not general AnTT. A result set is
an integer bitset: bit r means the contract permits returning r. The boundary
baseline runs the same parser with only three candidate values for each byte.
Both solvers use only the displayed signatures. A separate cross-check compares
the parsed relations with the Python predicates over the full byte domain.
"""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import operator
import re
from typing import Callable

from tests.contract_oracle import audit as audit_predicates
from tracks.contracts.__main__ import assignment, correct
from tracks.contracts.cases import CASES, PAIRS, Case


BOUNDARY = (0, 254, 255)
BYTES = range(256)
RESULT_BITS = tuple((r, 1 << r) for r in BYTES)
COMPARE = {"≡": operator.eq, "≤": operator.le, "<": operator.lt}
PRECEDENCE = {"→": 0, "×": 1, "≡": 2, "≤": 2, "<": 2, "+": 3, "*": 4, "%": 4}
CLAUSE = re.compile(r"\s*(requires|ensures)(?:\s+\w+)?\s*\{([^{}]+)\}")
HEADER = re.compile(r"^pub fn \w+\(x: u8, y: u8\) -> u8", re.MULTILINE)


@dataclass(frozen=True)
class Term:
    """Arithmetic term equal to offset(x, y) + coefficient * result."""
    offset: Callable[[int, int], int]
    coefficient: int = 0
    literal: int | None = None


def arithmetic(left: Term, op: str, right: Term) -> Term:
    if op == "+":
        return Term(lambda x, y: left.offset(x, y) + right.offset(x, y),
                    left.coefficient + right.coefficient)
    if op == "*" and right.literal is None:
        left, right = right, left
    k = right.literal
    if op == "*" and k is not None:
        return Term(lambda x, y: left.offset(x, y) * k, left.coefficient * k)
    if op == "%" and k and not left.coefficient:
        return Term(lambda x, y: left.offset(x, y) % k)
    raise ValueError(f"unsupported arithmetic {op}: use constant factors or input % positive literal")


def predicate(text, domain=BYTES):
    """Parse one proposition, failing on unknown tokens or unsupported types."""
    full = sum(1 << r for r in domain)

    def parse(tokens):
        if not tokens:
            raise ValueError(f"missing operand in {text!r}")
        if len(tokens) == 1:
            value = tokens[0]
            if value.isdecimal():
                n = int(value)
                return Term(lambda x, y: n, literal=n)
            if value in ("x", "y", "result"):
                return Term(lambda x, y: x if value == "x" else y if value == "y" else 0,
                            int(value == "result"))
            raise ValueError(f"unknown token {value!r}")

        # Split at the least binding top-level operator. Implication groups right.
        depth, lowest = 0, len(PRECEDENCE)
        split = None
        for i, token in enumerate(tokens):
            if token == "(":
                depth += 1
            elif token == ")":
                depth -= 1
                if depth < 0:
                    raise ValueError(f"unmatched ')' in {text!r}")
            elif not depth and token in PRECEDENCE:
                level = PRECEDENCE[token]
                if level < lowest or (level == lowest and token != "→"):
                    split, lowest = i, level
        if depth:
            raise ValueError(f"unmatched '(' in {text!r}")
        if split is None:
            if tokens[0] == "(" and tokens[-1] == ")":
                return parse(tokens[1:-1])
            raise ValueError(f"malformed expression {text!r}")

        op = tokens[split]
        left, right = parse(tokens[:split]), parse(tokens[split + 1:])
        if op in ("×", "→"):
            if not callable(left) or not callable(right):
                raise ValueError(f"expected propositions around {op!r}")
            if op == "×":
                return lambda x, y: left(x, y) & right(x, y)
            return lambda x, y: (full ^ left(x, y)) | right(x, y)
        if not isinstance(left, Term) or not isinstance(right, Term):
            raise ValueError(f"expected numbers around {op!r}")
        if op not in COMPARE:
            return arithmetic(left, op, right)
        compare = COMPARE[op]
        slope = left.coefficient - right.coefficient
        if not slope:
            return lambda x, y: full if compare(left.offset(x, y), right.offset(x, y)) else 0

        @lru_cache(maxsize=2048)
        def mask(delta):
            return sum(1 << r for r in domain if compare(delta + slope * r, 0))

        return lambda x, y: mask(left.offset(x, y) - right.offset(x, y))

    rule = parse(re.findall(r"[A-Za-z_]\w*|[0-9]+|\S", text))
    if not callable(rule):
        raise ValueError(f"expected a proposition: {text!r}")
    return rule


def parse_signature(text, domain):
    header = HEADER.search(text)
    if not header:
        raise ValueError("expected public two-byte function")
    requires, ensures = [], []
    pos = header.end()
    while match := CLAUSE.match(text, pos):
        kind, clause = match.groups()
        if kind == "requires" and re.search(r"\bresult\b", clause):
            raise ValueError("a precondition cannot depend on the return value")
        (requires if kind == "requires" else ensures).append(predicate(clause, domain))
        pos = match.end()
    if not ensures or not re.fullmatch(r";|\{\s*\w+\(x, y\)\s*\}", text[pos:].strip()):
        raise ValueError(f"malformed or unsupported contract: {text!r}")
    full = sum(1 << r for r in domain)

    def permitted(x, y):
        values = full
        for rule in ensures:
            values &= rule(x, y)
        return values

    return lambda x, y: all(rule(x, y) for rule in requires), permitted


def compare_relations(public: dict[str, str], case: Case) -> None:
    """Compare each displayed clause set with its separately written predicates.

    Check both signatures even on inputs outside the caller's domain. A change
    there can otherwise go unnoticed when another caller uses the same provider.
    """
    sides = (
        ("caller", *parse_signature(public["client.rt"], BYTES), case.caller),
        ("provider", *parse_signature(public["provider.txt"], BYTES), case.provider),
    )
    for x, y in product(BYTES, repeat=2):
        for role, accepts, permitted, model in sides:
            eligible = accepts(x, y)
            if eligible != model.accepts(x, y):
                side = "text" if eligible else "predicate"
                raise ValueError(f"{role} x={x} y={y} accepted by {side} only")

            # Keep one pair of masks at a time. A symmetric difference catches
            # both extra and missing results, including swaps with equal counts.
            displayed = permitted(x, y)
            allows = model.permits
            modeled = sum(bit for r, bit in RESULT_BITS if allows(x, y, r))
            difference = displayed ^ modeled
            if difference:
                first = difference & -difference
                result = first.bit_length() - 1
                side = "text" if first & displayed else "predicate"
                raise ValueError(f"{role} x={x} y={y} result={result} permitted by {side} only")


def solve(public, domain=BYTES):
    caller, promised = parse_signature(public["client.rt"], domain)
    provider, allowed = parse_signature(public["provider.txt"], domain)
    inputs = outputs = accepted = 0
    input_gap = output_gap = None
    for x, y in product(domain, repeat=2):
        if not caller(x, y):
            continue
        accepted += 1
        if not provider(x, y):
            inputs += 1
            input_gap = input_gap or {"decision": "input_gap", "x": x, "y": y}
            continue
        feasible = allowed(x, y)
        if domain == BYTES and not feasible:
            raise ValueError(f"provider has no permitted result at {(x, y)}")
        gaps = feasible & ~promised(x, y)
        if gaps:
            outputs += 1
            output_gap = output_gap or {"decision": "output_gap", "x": x, "y": y,
                                        "result": (gaps & -gaps).bit_length() - 1}
    if domain == BYTES and not accepted:
        raise ValueError("empty caller domain")
    return input_gap or output_gap or {"decision": "reuse"}, inputs, outputs


def main():
    discrepancies = []
    passed = {}
    for name, case in sorted(CASES.items()):
        text = assignment(name)
        try:
            compare_relations(text, case)
        except ValueError as error:
            raise SystemExit(f"{name}: {error}") from error
        guess, _, _ = solve(text, BOUNDARY)
        answer, inputs, outputs = solve(text)
        derived = (answer["decision"], inputs, outputs)
        expected = audit_predicates(case)
        if derived != expected or not correct(name, answer):
            discrepancies.append(f"{name}: text {derived}, predicates {expected}, key {case.decision}, "
                                 f"witness {answer}")
        passed[name] = correct(name, guess)
        print(f"{name}: text={derived}, boundary={guess}, "
              f"{'pass' if passed[name] else 'miss'}", flush=True)
    pairs = sum(passed[p.good_id] and passed[p.bad_id] for p in PAIRS)
    print(f"Boundary {BOUNDARY}: {sum(passed.values())}/{len(passed)} cases, "
          f"{pairs}/{len(PAIRS)} pairs")
    if discrepancies:
        raise SystemExit("\n".join(discrepancies))
    print("Caller and provider eligibility and result sets agree for every byte pair.")
    print("Text labels, gap counts and witnesses agree with the grading predicates.")


if __name__ == "__main__":
    main()
