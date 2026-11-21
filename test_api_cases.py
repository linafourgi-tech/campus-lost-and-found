"""Role 6 test cases TC-01..TC-14 for the Campus Lost and Found Flask routes.
Place in the repo root next to app.py and run: python -m unittest test_api_cases -v
"""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app import create_app


class ApiCases(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        db_path = Path(self.tmp.name) / "t.sqlite"
        self.app = create_app({"DATABASE": str(db_path), "SECRET_KEY": "test-only", "TESTING": True})
        self.app.test_cli_runner().invoke(args=["init-db"])
        db = sqlite3.connect(db_path)
        with db:
            db.executemany("INSERT INTO users VALUES (?, ?)",
                           [(1, "student"), (2, "staff"), (3, "student")])
            db.executemany("INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?)", [
                (1, 1, "lost", "Black backpack", "bag", "Library", "2026-11-16"),
                (2, 2, "found", "Black backpack", "bag", "Library", "2026-11-16"),
                (3, 2, "found", "Grey backpack", "bag", "Cafeteria", "2026-11-15"),
                (4, 2, "found", "Keys", "keys", "Library", "2026-11-16"),
            ])
        db.close()
        self.student, self.other, self.staff, self.anon = (self.app.test_client() for _ in range(4))
        for client, uid in ((self.student, 1), (self.staff, 2), (self.other, 3)):
            with client.session_transaction() as s:
                s["user_id"] = uid

    def tearDown(self):
        self.tmp.cleanup()

    def claim(self, detail="Blue initials inside"):
        return self.student.post("/reports/found/2/claims", json={"identifying_detail": detail})

    def test_tc04_found_list_hides_returned_and_private_data(self):
        items = self.student.get("/reports/found").json
        self.assertEqual({i["id"] for i in items}, {2, 3, 4})
        self.assertNotIn("identifying_detail", items[0])

    def test_tc05_matches_same_category_same_location_first(self):
        ids = [m["id"] for m in self.student.get("/reports/lost/1/matches").json]
        self.assertEqual(ids, [2, 3])  # keys (category mismatch) excluded

    def test_tc06_other_student_cannot_see_matches(self):
        self.assertEqual(self.other.get("/reports/lost/1/matches").status_code, 404)

    def test_tc07_no_session_returns_401(self):
        self.assertEqual(self.anon.get("/reports/found").status_code, 401)
        self.assertEqual(self.anon.get("/staff/claims").status_code, 401)

    def test_tc08_submit_claim(self):
        r = self.claim()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json["status"], "pending")

    def test_tc08b_claim_validation(self):
        self.assertEqual(self.claim("   ").status_code, 400)
        self.assertEqual(self.claim("x" * 501).status_code, 400)
        self.assertEqual(self.student.post("/reports/found/2/claims", data="a").status_code, 415)
        self.assertEqual(self.student.post("/reports/found/99/claims",
                                           json={"identifying_detail": "a"}).status_code, 409)

    def test_tc09_tc10_tc11_staff_access_rules(self):
        cid = self.claim().json["id"]
        self.assertEqual(self.student.get("/staff/claims").status_code, 403)
        self.assertEqual(self.student.get(f"/staff/claims/{cid}").status_code, 403)
        self.assertEqual(len(self.staff.get("/staff/claims").json), 1)
        self.assertEqual(self.staff.get(f"/staff/claims/{cid}").json["identifying_detail"],
                         "Blue initials inside")
        self.assertEqual(self.staff.get("/staff/claims/999").status_code, 404)

    def test_tc12_reject_blocks_handover(self):
        cid = self.claim().json["id"]
        self.assertEqual(self.staff.post(f"/staff/claims/{cid}/review", json={"verified": False}).json["status"], "rejected")
        self.assertEqual(self.staff.post(f"/staff/claims/{cid}/handover", json={}).status_code, 409)
        self.assertEqual(self.staff.post(f"/staff/claims/{cid}/review", json={"verified": True}).status_code, 409)

    def test_tc12b_review_validation(self):
        cid = self.claim().json["id"]
        self.assertEqual(self.staff.post(f"/staff/claims/{cid}/review", json={"verified": "yes"}).status_code, 400)

    def test_tc13_tc14_tc15_approve_then_handover(self):
        cid = self.claim().json["id"]
        self.assertEqual(self.staff.post(f"/staff/claims/{cid}/handover", json={}).status_code, 409)
        self.assertEqual(self.staff.post(f"/staff/claims/{cid}/review", json={"verified": True}).json["status"], "approved")
        self.assertEqual(self.student.post(f"/staff/claims/{cid}/handover", json={}).status_code, 403)
        self.assertEqual(self.staff.post(f"/staff/claims/{cid}/handover", json={}).status_code, 201)

    def test_tc16_tc17_duplicate_handover_and_item_removed(self):
        cid = self.claim().json["id"]
        self.staff.post(f"/staff/claims/{cid}/review", json={"verified": True})
        self.staff.post(f"/staff/claims/{cid}/handover", json={})
        self.assertEqual(self.staff.post(f"/staff/claims/{cid}/handover", json={}).status_code, 409)
        self.assertEqual([m["id"] for m in self.student.get("/reports/lost/1/matches").json], [3])
        self.assertNotIn(2, [i["id"] for i in self.student.get("/reports/found").json])
        self.assertEqual(self.claim().status_code, 409)  # item no longer claimable


if __name__ == "__main__":
    unittest.main()
