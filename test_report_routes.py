"""Role 6: tests for POST /reports/lost and POST /reports/found (report_routes.py).
Run from the repo root: python -m unittest test_report_routes -v
"""
from datetime import date, timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app import create_app

GOOD = {"title": "Black backpack", "category": "Bags & Backpacks",
        "location": "Main Library", "item_date": "2026-11-16"}


class ReportRoutes(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "t.sqlite"
        self.app = create_app({"DATABASE": str(self.db_path), "SECRET_KEY": "test-only", "TESTING": True})
        self.app.test_cli_runner().invoke(args=["init-db"])
        db = sqlite3.connect(self.db_path)
        with db:
            db.executemany("INSERT INTO users VALUES (?, ?)", [(1, "student"), (2, "staff"), (3, "student")])
        db.close()
        self.student, self.staff, self.other, self.anon, self.ghost = (self.app.test_client() for _ in range(5))
        for c, uid in ((self.student, 1), (self.staff, 2), (self.other, 3), (self.ghost, 99)):
            with c.session_transaction() as s:
                s["user_id"] = uid

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        db = sqlite3.connect(self.db_path)
        try:
            return db.execute("SELECT id, reporter_id, kind, title, category, location, item_date FROM reports").fetchall()
        finally:
            db.close()

    def post(self, client, kind, **changes):
        body = {**GOOD, **changes}
        return client.post(f"/reports/{kind}", json={k: v for k, v in body.items() if v is not ...})

    # RR01-RR04 happy paths and roles
    def test_rr01_student_creates_lost_report(self):
        r = self.post(self.student, "lost")
        self.assertEqual((r.status_code, r.json["kind"]), (201, "lost"))
        self.assertEqual(self.rows()[0][1:], (1, "lost", "Black backpack", "Bags & Backpacks", "Main Library", "2026-11-16"))

    def test_rr02_student_and_staff_can_create_found_report(self):
        self.assertEqual(self.post(self.student, "found").status_code, 201)
        self.assertEqual(self.post(self.staff, "found").status_code, 201)
        self.assertEqual([r[2] for r in self.rows()], ["found", "found"])

    def test_rr03_staff_cannot_create_lost_report(self):
        self.assertEqual(self.post(self.staff, "lost").status_code, 403)
        self.assertEqual(self.rows(), [])

    def test_rr04_login_and_known_user_required(self):
        self.assertEqual(self.post(self.anon, "lost").status_code, 401)
        self.assertEqual(self.post(self.anon, "found").status_code, 401)
        self.assertEqual(self.post(self.ghost, "found").status_code, 403)
        self.assertEqual(self.rows(), [])

    # RR05-RR09 validation
    def test_rr05_title_and_location_limits(self):
        for name in ("title", "location"):
            for bad in ("", "   ", "x" * 101, None, 5, ["a"]):
                with self.subTest(field=name, value=bad):
                    self.assertEqual(self.post(self.student, "lost", **{name: bad}).status_code, 400)
            self.assertEqual(self.post(self.student, "lost", **{name: "x" * 100}).status_code, 201)

    def test_rr06_missing_fields_rejected(self):
        for name in GOOD:
            with self.subTest(missing=name):
                self.assertEqual(self.post(self.student, "lost", **{name: ...}).status_code, 400)
        self.assertEqual(self.rows(), [])

    def test_rr07_category_must_be_in_fixed_list(self):
        for bad in ("bag", "Wallet", "bags & backpacks", "", None):
            with self.subTest(category=bad):
                self.assertEqual(self.post(self.student, "lost", category=bad).status_code, 400)
        for good in ("Electronics", "IDs & Cards", "Keys", "Wallets", "Other"):
            self.assertEqual(self.post(self.student, "lost", category=good).status_code, 201)

    def test_rr08_date_rules(self):
        today = date.today()
        for bad in ("abc", "2026-13-01", "2026-02-30", "16/11/2026", "", None, 20261116):
            with self.subTest(item_date=bad):
                self.assertEqual(self.post(self.student, "lost", item_date=bad).status_code, 400)
        self.assertEqual(self.post(self.student, "lost", item_date=(today + timedelta(days=1)).isoformat()).status_code, 400)
        self.assertEqual(self.post(self.student, "lost", item_date=today.isoformat()).status_code, 201)

    def test_rr09_request_body_rules(self):
        self.assertEqual(self.student.post("/reports/lost", data="x=1").status_code, 415)
        self.assertEqual(self.student.post("/reports/lost", json=["a"]).status_code, 400)
        self.assertEqual(self.student.get("/reports/lost").status_code, 405)

    # RR10-RR12 data handling and integration with matching
    def test_rr10_text_is_trimmed_and_markup_stored_as_text(self):
        r = self.post(self.student, "lost", title="  <script>alert(1)</script>  ")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.rows()[0][3], "<script>alert(1)</script>")

    def test_rr11_location_is_not_checked_against_a_list(self):
        # Documented behaviour: the UI offers a fixed list, the server accepts any 1-100 characters.
        self.assertEqual(self.post(self.student, "lost", location="Mars base").status_code, 201)

    def test_rr12_new_reports_work_with_matching_and_listing(self):
        lost = self.post(self.student, "lost").json["id"]
        found = self.post(self.other, "found").json["id"]
        self.post(self.other, "found", category="Keys")
        ids = [m["id"] for m in self.student.get(f"/reports/lost/{lost}/matches").json]
        self.assertEqual(ids, [found])
        self.assertEqual(len(self.student.get("/reports/found").json), 2)


if __name__ == "__main__":
    unittest.main()
