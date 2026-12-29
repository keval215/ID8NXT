"""Checks on the evaluator plus a controlled range diagnostic for the app."""
import unittest
from collections import Counter

from benchmark import CON, NEG, POS, cases, metrics, predict


class BenchmarkTests(unittest.TestCase):
    def test_policy_composition(self):
        rows = list(cases("policy"))
        self.assertEqual(Counter(row[-1] for row in rows), {POS: 20, NEG: 20, CON: 20})
        self.assertEqual(len({row[0] for row in rows}), len(rows))
        self.assertEqual(len({(row[1], row[2]) for row in rows}), len(rows))

    def test_fresh_cases_are_separate(self):
        old = list(cases("policy"))
        fresh = list(cases("fresh"))
        self.assertEqual(len(fresh), 60)
        self.assertEqual(len(set(i for i, *_ in fresh)), 60)
        self.assertEqual(Counter(y for *_, y in fresh), {POS: 20, CON: 20, NEG: 20})
        for column in (1, 2):
            self.assertTrue({r[column].casefold() for r in old}.isdisjoint(
                {r[column].casefold() for r in fresh}))

    def test_three_way_and_binary_agreement_are_distinct(self):
        scores = metrics([(POS, POS), (POS, NEG), (CON, NEG), (NEG, POS), (NEG, NEG)], True)
        self.assertEqual(scores["matrix"], [[1, 0, 1], [0, 0, 1], [1, 0, 1]])
        self.assertEqual(scores["accuracy"], 0.4)
        self.assertEqual(scores["binary_accuracy"], 0.6)
        self.assertEqual(scores["precision"], 0.5)
        self.assertEqual(scores["recall"], 0.5)
        self.assertAlmostEqual(scores["false_approval"], 1/3, places=6)

    def test_no_approvals_do_not_imply_perfect_precision(self):
        scores = metrics([(POS, NEG), (NEG, NEG)], False)
        self.assertIsNone(scores["precision"])
        self.assertEqual(scores["macro_f1"], 0.333333)
        self.assertEqual(scores["recall"], 0)

    def test_all_claims_must_be_supported(self):
        ref = "Pickup is free."
        self.assertEqual(predict(ref, "Pickup is free. Delivery is free.", "rules", None), NEG)
        self.assertEqual(predict(ref, "Pickup is free. Pickup is not free.", "rules", None), CON)


class RangeDiagnostic(unittest.TestCase):
    def test_durations_against_independent_set_oracle(self):
        # With boundaries at integer days 1..5, sample each boundary, the
        # space between consecutive boundaries, and values on either side.
        values = [n / 2 for n in range(13)]
        durations = {}
        for n in range(1, 6):
            unit = "day" if n == 1 else "days"
            durations[f"exactly {n} {unit}"] = {n}
            durations[f"within {n} {unit}"] = {d for d in values if d <= n}
            durations[f"under {n} {unit}"] = {d for d in values if d < n}
            durations[f"over {n} {unit}"] = {d for d in values if d > n}
            durations[f"at least {n} {unit}"] = {d for d in values if d >= n}
            for end in range(n + 1, 6):
                durations[f"{n}–{end} days"] = {d for d in values if n <= d <= end}
        self.assertEqual(len(durations), 35)
        for source, allowed in durations.items():
            for claim, promised in durations.items():
                expected = POS if allowed <= promised else CON if allowed.isdisjoint(promised) else NEG
                actual = predict(f"Delivery takes {source}.", f"Delivery takes {claim}.", "rules", None)
                self.assertEqual(actual, expected, (source, claim))
