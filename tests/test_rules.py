"""Rule engine tests: 16 lines that must be flagged (all 13 CCPA patterns) and 4 that must not."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from detector import detect, trust_score, grade  # noqa: E402

POSITIVE = [
    (1, "Only 3 left in stock - order now"), (1, "Hurry! Offer ends in 10 minutes"), (1, "Countdown 08:59:41"),
    (2, "Travel insurance added to your cart automatically"), (3, "No thanks, I don't want to save money"),
    (4, "Sign up to continue reading this article"), (5, "Your free trial will auto-renew at Rs 499 per month"),
    (5, "To cancel, please call our support line"), (6, "Best value - most popular plan"),
    (7, "Advertised price may change at checkout"), (8, "Convenience fee added at the last step"),
    (9, "Sponsored: top picks for you"), (10, "Download our app for a better experience"),
    (11, "Uncheck this box if you do not want to opt out of emails"),
    (12, "You will be automatically charged every month"), (13, "Your computer is infected, call Microsoft support"),
]
NEGATIVE = ["Add to cart", "Read our return policy", "Free delivery on orders above Rs 499", "Select a delivery address"]


class RuleEngineTests(unittest.TestCase):
    def test_flagged_lines_map_to_expected_pattern(self):
        for pid, text in POSITIVE:
            with self.subTest(text=text):
                found = {f["ccpa_id"] for f in detect([text], use_ml=False)}
                self.assertIn(pid, found)

    def test_normal_lines_are_not_flagged(self):
        for text in NEGATIVE:
            with self.subTest(text=text):
                self.assertEqual(detect([text], use_ml=False), [])

    def test_all_13_patterns_have_a_rule(self):
        self.assertEqual({p for p, _ in POSITIVE}, set(range(1, 14)))

    def test_clean_page_scores_100(self):
        self.assertEqual(trust_score([]), 100)

    def test_per_pattern_penalty_is_capped_at_20(self):
        findings = [{"ccpa_id": 1, "severity": 3}] * 5      # 5 x 9 = 45 -> capped at 20
        self.assertEqual(trust_score(findings), 80)

    def test_sample_page_score_and_grade(self):
        lines = ["Only 3 left in stock - order now", "Hurry! Offer ends in 10 minutes", "No thanks, I don't want to save money",
                 "Plus applicable taxes and handling fees", "Your free trial will auto-renew at Rs 499",
                 "Your computer is infected, call Microsoft support", "Add to cart", "Read our return policy"]
        found = detect(lines, use_ml=False)
        self.assertEqual(trust_score(found), 52)
        self.assertEqual(grade(52), "Moderate risk")


if __name__ == "__main__":
    unittest.main()
