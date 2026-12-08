"""End-to-end tests through the Flask test client (fresh temporary database)."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ["DG_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ.pop("DG_ALLOW_PRIVATE", None)
import app as dg  # noqa: E402

TEXTS = ["Only 3 left in stock - order now", "Hurry! Offer ends in 10 minutes", "No thanks, I don't want to save money",
         "Plus applicable taxes and handling fees", "Your free trial will auto-renew at Rs 499",
         "Your computer is infected, call Microsoft support", "Add to cart", "Read our return policy"]


class PlatformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = dg.app.test_client()
        r = cls.c.post("/register", data={"email": "auditor@example.com", "password": "password123", "role": "auditor"})
        assert r.status_code == 302
        r = cls.c.post("/login", data={"email": "auditor@example.com", "password": "password123"})
        assert r.status_code == 302
        cls.scan = cls.c.post("/api/scan", json={"url": "https://shop.example/cart", "texts": TEXTS}).get_json()

    def test_scan_returns_score_and_five_patterns(self):
        self.assertEqual(self.scan["score"], 52)
        self.assertEqual(len({f["ccpa_id"] for f in self.scan["findings"]}), 5)

    def test_feedback_is_stored(self):
        r = self.c.post("/api/feedback", json={"finding_id": self.scan["findings"][0]["id"], "is_false_positive": True})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.post("/api/feedback", json={"finding_id": 99999}).status_code, 404)

    def test_stats_and_leaderboard(self):
        self.assertEqual(self.c.get("/api/stats").status_code, 200)
        board = self.c.get("/api/leaderboard").get_json()
        self.assertEqual(board[0]["domain"], "shop.example")

    def test_pages_render(self):
        for path in ("/dashboard", "/audit", "/leaderboard", "/feedback", f"/report/{self.scan['scan_id']}"):
            with self.subTest(path=path):
                self.assertEqual(self.c.get(path).status_code, 200)

    def test_pdf_report(self):
        r = self.c.get(f"/report/{self.scan['scan_id']}.pdf")
        self.assertEqual((r.status_code, r.mimetype), (200, "application/pdf"))

    def test_ssrf_protection(self):
        for url in ("http://127.0.0.1:5000/", "http://169.254.169.254/latest/meta-data"):
            with self.subTest(url=url):
                r = self.c.post("/api/audit", json={"url": url})
                self.assertEqual(r.status_code, 400)

    def test_anonymous_access_rules(self):
        anon = dg.app.test_client()
        self.assertEqual(anon.post("/api/scan", json={"url": "https://x.example", "texts": ["Hurry! last chance"]}).status_code, 200)
        self.assertEqual(anon.post("/api/audit", json={"url": "https://x.example"}).status_code, 401)
        self.assertEqual(anon.get("/dashboard").status_code, 302)

    def test_reports_are_private_to_the_owner(self):
        other = dg.app.test_client()
        other.post("/register", data={"email": "other@example.com", "password": "password123", "role": "consumer"})
        other.post("/login", data={"email": "other@example.com", "password": "password123"})
        self.assertEqual(other.get(f"/report/{self.scan['scan_id']}").status_code, 404)


if __name__ == "__main__":
    unittest.main()
