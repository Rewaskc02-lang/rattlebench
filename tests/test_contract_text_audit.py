"""Regression and fault controls for the byte-contract text audit."""

from dataclasses import replace
import unittest
from unittest.mock import patch

from tests.contract_oracle import audit
from tests.contract_text_audit import compare_relations, main, solve
from tracks.contracts.__main__ import assignment, correct
from tracks.contracts.cases import CASES, signature


class RelationTests(unittest.TestCase):
    def test_agreement_can_include_a_real_output_gap(self):
        public = assignment("elm")
        compare_relations(public, CASES["elm"])
        witness = {"decision": "output_gap", "x": 1, "y": 1, "result": 1}
        self.assertEqual(solve(public), (witness, 0, 1))

    def test_equal_sizes_report_the_lowest_differing_result(self):
        case = CASES["elm"]
        public = assignment("elm")
        provider = replace(case.provider, ensures=("3 ≤ result", "result ≤ 4"),
                           permits=lambda x, y, r: r in (3, 5))
        public["provider.txt"] = signature(case.pair.name, provider) + ";\n"
        with self.assertRaisesRegex(ValueError, "provider x=0 y=0 result=4 permitted by text only"):
            compare_relations(public, replace(case, provider=provider))

    def test_swap_preserves_counts_and_witness_but_fails_the_command(self):
        case = CASES["elm"]
        public = assignment("elm")
        witness, inputs, outputs = solve(public)

        # At y=0 either 0 or 1 satisfies the caller. Exchange the provider's
        # singleton sets {0} and {1} without changing the sole gap at (1, 1).
        def swapped(x, y, r):
            if y == 0 and x in (0, 1):
                x = 1 - x
            return case.provider.permits(x, y, r)

        changed = replace(case, provider=replace(case.provider, permits=swapped))
        self.assertEqual(audit(changed), (witness["decision"], inputs, outputs))
        with patch.dict(CASES, {"elm": changed}, clear=True):
            self.assertEqual(assignment("elm"), public)
            self.assertTrue(correct("elm", witness))
            message = "elm: provider x=0 y=0 result=0 permitted by text only"
            with self.assertRaisesRegex(SystemExit, message):
                main()

    def test_caller_input_eligibility(self):
        case = CASES["poppy"]
        caller = replace(case.caller, accepts=lambda x, y: x + y <= 2)
        changed = replace(case, pair=replace(case.pair, caller=caller))
        with self.assertRaisesRegex(ValueError, "caller x=0 y=2 accepted by predicate only"):
            compare_relations(assignment("poppy"), changed)

    def test_provider_input_outside_caller_domain(self):
        case = CASES["poppy"]
        provider = replace(case.provider, accepts=lambda x, y: x + y <= 1)
        with self.assertRaisesRegex(ValueError, "provider x=1 y=1 accepted by text only"):
            compare_relations(assignment("poppy"), replace(case, provider=provider))

    def test_caller_output_never_offered_by_provider(self):
        case = CASES["poppy"]
        caller = replace(case.caller, permits=lambda x, y, r: r + y < 1)
        changed = replace(case, pair=replace(case.pair, caller=caller))
        with self.assertRaisesRegex(ValueError, "caller x=0 y=0 result=1 permitted by text only"):
            compare_relations(assignment("poppy"), changed)

    def test_last_byte_outside_both_input_domains(self):
        case = CASES["poppy"]

        def extra(x, y, r):
            return case.provider.permits(x, y, r) or (x == 0 and y == 255 and r == 255)

        changed = replace(case, provider=replace(case.provider, permits=extra))
        message = "provider x=0 y=255 result=255 permitted by predicate only"
        with self.assertRaisesRegex(ValueError, message):
            compare_relations(assignment("poppy"), changed)
