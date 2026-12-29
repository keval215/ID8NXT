import json
from importlib.util import find_spec
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from checker import check, split_claims
from groundcheck import EXAMPLES, ROOT


def labels(report):
    return [row["verdict"] for row in report["results"]]


class CheckerTests(unittest.TestCase):
    def assert_verdict(self, policy, answer, expected):
        result = check(policy, answer)
        self.assertEqual(labels(result), [expected], result)

    def test_all_examples(self):
        expected = {
            "supported": ["supported", "supported"],
            "unsupported": ["unsupported", "unsupported"],
            "mixed": ["supported", "contradicted", "unsupported"],
            "contradiction": ["contradicted"],
            "omission": ["supported"],
            "unrelated": ["unsupported"],
            "paraphrase": ["supported"] * 3,
            "ranges": ["supported", "unsupported", "contradicted"],
            "limits": ["supported", "contradicted", "unsupported"],
        }
        self.assertEqual(expected.keys(), EXAMPLES.keys())
        for name, sample in EXAMPLES.items():
            with self.subTest(name=name):
                report = check(**sample)
                self.assertEqual(labels(report), expected[name])
                self.assertEqual(report["unverified"], [])
                self.assertEqual(report["missing"], ["A receipt is required for exchanges."]
                                 if name == "omission" else [])

    def test_verbatim_evidence(self):
        report = check(**EXAMPLES["mixed"])
        self.assertEqual([row["evidence"] for row in report["results"]], [
            ["Customers can return unused items within 30 days of delivery."],
            ["Refunds take 5 business days."], []])

    def test_split_clauses(self):
        text = "1. Shoes and bags are eligible.\n- Shipping costs $4.99, but pickup is free."
        self.assertEqual(split_claims(text), [
            "Shoes and bags are eligible.", "Shipping costs $4.99", "pickup is free."])
        self.assertEqual(len(split_claims("If you join, shipping is free and returns are free.")), 1)

    def test_restrictions_and_roles(self):
        for policy, claim in [
            ("Shipping is free for members.", "Shipping is free."),
            ("The buyer pays the seller.", "The seller pays the buyer."),
            ("If you join, shipping is free and returns are free.", "Returns are free."),
            ("You can return unused items within 30 days.", "You can return items within 30 days."),
            ("We deliver to zone 1.", "We deliver to zone 2."),
            ("Plan A costs $5.", "Plan B costs $5."),
        ]:
            with self.subTest(policy=policy):
                self.assert_verdict(policy, claim, "unsupported")

    def test_contradictions(self):
        self.assert_verdict("You can cancel.", "You can't cancel.", "contradicted")
        self.assert_verdict("Gift cards are non-refundable.", "Gift cards are refundable.", "contradicted")
        self.assert_verdict("Returns are permitted.", "Returns are not allowed.", "contradicted")

    def test_conflicting_policy(self):
        for policy in ["Pickup is free. Pickup is not free.", "Pickup is not free. Pickup is free."]:
            result = check(policy, "Pickup is free.")["results"][0]
            self.assertEqual(result["verdict"], "unsupported")
            self.assertEqual(len(result["evidence"]), 2)

    def test_requirement_must_be_supported_and_covered(self):
        report = check("Refunds take 5 days.", "Refunds take 7 days.",
                       ["Refunds take 5 days.", "Shipping is free."])
        self.assertEqual(report["missing"], ["Refunds take 5 days."])
        self.assertEqual(report["unverified"], ["Shipping is free."])

    def test_weaker_claim_cannot_fulfill_stronger_requirement(self):
        required = "Delivery takes 3–5 days."
        report = check(required, "Delivery takes up to 5 days.", required)
        self.assertEqual(labels(report), ["supported"])
        self.assertEqual(report["missing"], [required])

    def test_paraphrases_and_asymmetry(self):
        self.assert_verdict("Support is available by email.", "You can reach us via email.", "supported")
        self.assert_verdict("We'll credit your card.", "You'll receive a refund.", "supported")
        self.assert_verdict("You'll receive a refund.", "We'll credit your card.", "unsupported")
        self.assert_verdict("We process refunds in 3–5 business days.",
                            "Refunds are processed within five working days.", "supported")

    def test_deadline_direction(self):
        self.assert_verdict("Orders ship within 2 days.", "Orders ship within 5 days.", "supported")
        self.assert_verdict("Orders ship within 5 days.", "Orders ship within 2 days.", "unsupported")

    def test_permission_direction(self):
        policy = "Returns are accepted within thirty days."
        self.assert_verdict(policy, "You can return items within 20 days.", "supported")
        self.assert_verdict(policy, "You can return items within 60 days.", "unsupported")

    def test_ranges_and_partial_overlap(self):
        policy = "Delivery takes between 3 and 5 days."
        for duration, expected in [
            ("3–5 days", "supported"), ("2 to 6 days", "supported"),
            ("within 5 days", "supported"), ("at least 3 days", "supported"),
            ("4 days", "unsupported"), ("4-7 days", "unsupported"),
            ("5 to 7 days", "unsupported"), ("less than 3 days", "contradicted"),
            ("over 5 days", "contradicted"), ("exactly 7 days", "contradicted"),
        ]:
            with self.subTest(duration=duration):
                self.assert_verdict(policy, f"Delivery takes {duration}.", expected)

    def test_decimal_money_and_boundaries(self):
        self.assert_verdict("Delivery costs $4.99.", "Delivery costs $5.99.", "contradicted")
        self.assert_verdict("Delivery costs $4.99.", "Delivery costs under $5.", "supported")
        self.assert_verdict("Delivery costs $5.", "Delivery costs under $5.", "contradicted")
        self.assert_verdict("Delivery costs $5.", "Delivery costs at most $5.", "supported")
        self.assert_verdict("Fees are 10–20%.", "Fees are over 20%.", "contradicted")
        self.assert_verdict("Fees are between $8 and $12.", "Fees are $10.", "unsupported")

    def test_repeated_units_and_time_phrasing(self):
        self.assert_verdict("Discounts are 10% to 20%.", "Discounts are at most 20%.", "supported")
        self.assert_verdict("Refunds take between 3 days and 5 days.", "Refunds take at most 5 days.", "supported")
        self.assert_verdict("Delivery is within 5 days.", "Delivery takes 6 days.", "contradicted")
        self.assert_verdict("Orders ship in 3–5 days.", "Orders ship within five days.", "supported")

    def test_qualification_and_strict_threshold(self):
        policy = "Shipping is free on orders over $50."
        self.assert_verdict(policy, "Shipping is free for orders over $100.", "supported")
        self.assert_verdict(policy, "Shipping is free for orders at least $50.", "unsupported")
        self.assert_verdict(policy, "Shipping is free for orders over $30.", "unsupported")

    def test_units_and_identifiers(self):
        self.assert_verdict("Orders ship within 1 week.", "Orders ship within 7 days.", "supported")
        self.assert_verdict("Refunds take 3 business days.", "Refunds take 3 days.", "unsupported")
        self.assert_verdict("Refunds take 3 days.", "Refunds take 3 months.", "unsupported")
        self.assert_verdict("Delivery costs $5.", "Delivery costs €5.", "unsupported")
        self.assert_verdict("Item 1 costs $8.", "Item 2 costs $8.", "unsupported")

    def test_model_cannot_override_rules(self):
        def never_call(*args):
            self.fail("A numeric or restricted claim reached the model")
        for policy, claim in [
            ("Shipping is free for members.", "Shipping is free."),
            ("Orders ship within 2 days.", "Orders ship within 1 day."),
            ("A fee applies only on weekends.", "A fee applies."),
            ("Orders ship within 2 days.", "Orders ship within 2 business days."),
        ]:
            self.assertEqual(labels(check(policy, claim, paraphrase=never_call)), ["unsupported"])

    def test_empty_inputs(self):
        with self.assertRaisesRegex(ValueError, "policy"):
            check("", "Hello")
        with self.assertRaisesRegex(ValueError, "answer"):
            check("Hello", " ")

    def test_file_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in [("policy", "Shipping costs €5.\nPickup is free."),
                               ("answer", "Shipping costs €7."), ("facts", "Pickup is free.")]:
                (Path(folder) / name).write_text(text, encoding="utf-8")
            run = subprocess.run(
                [sys.executable, "-B", ROOT / "groundcheck.py", "policy", "answer", "--required",
                 "facts", "--json"], cwd=folder, capture_output=True, check=True)
            report = json.loads(run.stdout)
            self.assertEqual(labels(report), ["contradicted"])
            self.assertEqual(report["missing"], ["Pickup is free."])

    def test_unknown_example_fails(self):
        run = subprocess.run([sys.executable, "-B", ROOT / "groundcheck.py", "--example", "unknown"],
                             capture_output=True)
        self.assertNotEqual(run.returncode, 0)


@unittest.skipUnless(
    (ROOT / ".model/model.onnx").exists() and find_spec("onnxruntime") and find_spec("tokenizers"),
    "optional local model or dependencies unavailable")
class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from semantic import Paraphrases
        cls.model = Paraphrases()

    def test_novel_paraphrase(self):
        report = check("Your package can be tracked online.",
                       "You can monitor your parcel on the internet.", paraphrase=self.model)
        self.assertEqual(labels(report), ["supported"])
        self.assertIn("model", report["results"][0]["reason"])

    def test_reverse_direction_filters_extra_details(self):
        self.assertFalse(self.model("Shipping is free for members.", "Shipping is free."))
        self.assertFalse(self.model("The buyer pays the seller.", "The seller pays the buyer."))

    def test_dropped_eligibility_is_never_approved(self):
        for policy, answer in [
            ("You can get a refund with a valid receipt.", "You can get a refund."),
            ("VIP customers get free returns.", "Customers get free returns."),
            ("You can cancel prior to dispatch.", "You can cancel."),
            ("Parking is free for members.", "Parking is free."),
            ("Gold customers get free pickup.", "Silver customers get free pickup."),
            ("Returns are free on weekdays.", "Returns are free on Saturdays."),
            ("You can return unopened items within 10 days.", "You can return items within 10 days."),
            ("Delivery takes 5 business days.", "Delivery takes 5 days."),
            ("The seller pays the buyer.", "The buyer pays the seller."),
            ("Plan A costs $15.", "Plan B costs $15."),
        ]:
            with self.subTest(policy=policy):
                self.assertEqual(labels(check(policy, answer, paraphrase=self.model)), ["unsupported"])

    def test_quantity_context_and_opposite(self):
        policy = "Your files will be deleted in 24 hours."
        for duration, verdict in [("one day", "supported"), ("three days", "contradicted")]:
            answer = f"Your files will be erased in {duration}."
            row = check(policy, answer, paraphrase=self.model)["results"][0]
            self.assertEqual(row["verdict"], verdict)
            self.assertEqual(row["evidence"], [policy])
            self.assertIn("model", row["reason"])

    def test_opposite_paraphrase(self):
        report = check("Gift cards cannot be refunded.",
                       "You can get a refund for gift cards.", paraphrase=self.model)
        self.assertEqual(labels(report), ["contradicted"])

    def test_examples_stay_consistent(self):
        for name, sample in EXAMPLES.items():
            with self.subTest(name=name):
                self.assertEqual(check(**sample), check(**sample, paraphrase=self.model))


if __name__ == "__main__":
    unittest.main()
