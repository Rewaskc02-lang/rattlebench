"""Verify the worked truth table in the public contract review guide."""

from pathlib import Path
import unittest


class ContractWitnessDocsTests(unittest.TestCase):
    def test_example_lists_all_results_and_their_permissions(self):
        guide = (Path(__file__).resolve().parents[1] / "tracks/contracts/README.md").read_text(
            encoding="utf-8"
        )
        example = guide.split("## A four-value witness\n", 1)[1].split("\n## ", 1)[0]
        rows = [line for line in example.splitlines() if line.startswith("| ")][2:]
        provider_results, caller_results = {1, 2}, {1}
        expected = []
        for value in range(4):
            provider = "Yes" if value in provider_results else "No"
            caller = "Yes" if value in caller_results else "No"
            expected.append(f"| {value} | {provider} | {caller} |")
        self.assertEqual(rows, expected)
        self.assertEqual(provider_results - caller_results, {2})
