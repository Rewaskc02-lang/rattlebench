"""Check the decision when both contract gaps exist on a synthetic case."""

from dataclasses import replace
import unittest

from tests.contract_oracle import audit
from tests.contract_text_audit import solve
from tracks.contracts.cases import Case, Contract, Pair, signature


class ContractGapPriorityTests(unittest.TestCase):
    def test_input_gap_takes_priority_over_output_gap(self):
        caller = Contract(
            "x ≤ 2 × y ≡ 0", ("result ≡ x",),
            lambda x, y: x <= 2 and y == 0, lambda x, y, result: result == x,
        )
        excluded = Contract(
            "x ≤ 1 × y ≡ 0", ("x ≡ 0 → result ≤ 1", "0 < x → result ≡ x"),
            lambda x, y: x <= 1 and y == 0,
            lambda x, y, result: result in (0, 1) if x == 0 else result == x,
        )
        full = replace(excluded, requires=caller.requires, accepts=caller.accepts)
        pair = Pair("toy", "x", caller, caller, excluded, "toy-good", "toy-gap", (2, 0))
        for provider, decision, counts in (
            (excluded, {"decision": "input_gap", "x": 2, "y": 0}, (1, 1)),
            (full, {"decision": "output_gap", "x": 0, "y": 0, "result": 1}, (0, 1)),
        ):
            with self.subTest(decision=decision["decision"]):
                case = Case(pair, provider, decision["decision"])
                public = {"client.rt": signature("client", caller) + ";\n",
                          "provider.txt": signature("toy", provider) + ";\n"}
                self.assertEqual(audit(case), (decision["decision"], *counts))
                for domain in ((0, 1, 2), (2, 1, 0)):
                    self.assertEqual(solve(public, domain), (decision, *counts))
