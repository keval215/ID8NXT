"""Regression tests for policy scope, paraphrase, quantity and contradiction handling."""
import unittest

from checker import check



def verdict(policy, answer, model=None):
    return check(policy, answer, paraphrase=model)["results"][0]["verdict"]


class PolicyRules(unittest.TestCase):
    def test_opposing_wording(self):
        for policy, answer in [
            ("Bookings do not expire.", "Bookings expire."),
            ("Membership does not renew.", "Membership renews."),
            ("There is no booking fee.", "There is a booking fee."),
            ("Smoking is prohibited.", "Smoking is permitted."),
            ("A deposit is mandatory.", "A deposit is optional."),
            ("Parking is unavailable.", "Parking is available."),
            ("The store is closed on Mondays.", "The shop is open on Mondays."),
            ("You need a receipt to return a product.", "You can return products without proof of purchase."),
        ]:
            with self.subTest(policy=policy):
                self.assertEqual(verdict(policy, answer), "contradicted")
                self.assertEqual(verdict(answer, policy), "contradicted")

    def test_same_subject_different_units_and_phrasing(self):
        for policy, answer in [
            ("Your order will be delivered within 72 hours.", "Delivery takes up to three days."),
            ("You will receive your refund in 5 business days.", "Refunds take 5 working days."),
            ("Our response time is 12 hours.", "Our response time is within a day."),
            ("The price of pickup is £7.50.", "Pickup costs less than £8."),
            ("We charge $12 for overnight shipping.", "Overnight shipping costs 12 dollars."),
            ("Plus includes 8 GB of storage.", "The Plus plan comes with eight gigabytes of storage."),
        ]:
            with self.subTest(policy=policy):
                self.assertEqual(verdict(policy, answer), "supported")

    def test_changed_counts(self):
        for policy, answer in [
            ("The pass includes four visits.", "The pass includes six visits."),
            ("Pickup closes at 9 pm.", "Pickup closes at 9 am."),
            ("You earn five credits per visit.", "You earn four credits per visit."),
            ("We charge £8 for shipping.", "Shipping costs £6."),
        ]:
            with self.subTest(policy=policy):
                self.assertEqual(verdict(policy, answer), "contradicted")

    def test_qualifying_threshold_is_directional(self):
        policy = "Shipping is free on purchases over $80."
        self.assertEqual(verdict(policy, "Shipping is free on purchases over $30."), "unsupported")
        self.assertEqual(verdict(policy, "Shipping is free on orders over $90."), "supported")
        self.assertEqual(verdict(policy, "Free shipping on orders of $80 or more."), "unsupported")

    def test_scope_preserved(self):
        policy = "If you're a member, shipping is free."
        self.assertEqual(verdict(policy, "Members get free shipping."), "supported")
        self.assertEqual(verdict(policy, "Shipping is free."), "unsupported")
