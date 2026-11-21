"""Role 6: security, validation, role-matrix and persistence tests (should pass on main).

Run from the repo root: python -m unittest test_edge_cases -v
"""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app import create_app

STUDENT, STAFF, OTHER_STUDENT = 1, 2, 3

# (method, path, json body) for every route in app.py
ROUTES = [
    ("get", "/reports/found", None),
    ("get", "/reports/lost/1/matches", None),
    ("post", "/reports/found/2/claims", {"identifying_detail": "x"}),
    ("get", "/staff/claims", None),
    ("get", "/staff/claims/1", None),
    ("post", "/staff/claims/1/review", {"verified": True}),
    ("post", "/staff/claims/1/handover", {}),
]
STUDENT_ROUTES = ROUTES[:3]
STAFF_ROUTES = ROUTES[3:]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "t.sqlite"
        self.app = self.make_app()
        self.app.test_cli_runner().invoke(args=["init-db"])
        db = sqlite3.connect(self.db_path)
        with db:
            db.executemany("INSERT INTO users VALUES (?, ?)",
                           [(1, "student"), (2, "staff"), (3, "student")])
            db.executemany("INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?)", [
                (1, 1, "lost", "Wallet", "wallet", "Library", "2026-11-16"),
                (2, 2, "found", "Wallet", "wallet", "Library", "2026-11-16"),
                (3, 2, "found", "Keys", "keys", "Library", "2026-11-16"),
            ])
        db.close()
        self.student = self.client(STUDENT)
        self.staff = self.client(STAFF)
        self.other = self.client(OTHER_STUDENT)

    def make_app(self):
        return create_app({"DATABASE": str(self.db_path), "SECRET_KEY": "test-only", "TESTING": True})

    def client(self, user_id=None):
        c = self.app.test_client()
        if user_id is not None:
            with c.session_transaction() as s:
                s["user_id"] = user_id
        return c

    def tearDown(self):
        self.tmp.cleanup()


class AccessControl(Base):
    def test_ec01_every_route_requires_login(self):
        anon = self.client()
        for method, path, body in ROUTES:
            with self.subTest(route=f"{method.upper()} {path}"):
                self.assertEqual(getattr(anon, method)(path, json=body).status_code, 401)

    def test_ec02_student_cannot_use_staff_routes(self):
        for method, path, body in STAFF_ROUTES:
            with self.subTest(route=f"{method.upper()} {path}"):
                self.assertEqual(getattr(self.student, method)(path, json=body).status_code, 403)

    def test_ec03_staff_cannot_use_student_routes(self):
        for method, path, body in STUDENT_ROUTES:
            with self.subTest(route=f"{method.upper()} {path}"):
                self.assertEqual(getattr(self.staff, method)(path, json=body).status_code, 403)

    def test_ec04_bad_session_values_are_rejected(self):
        for bad in ("1", True, None, 1.0):
            with self.subTest(session_user_id=bad):
                self.assertEqual(self.client(bad).get("/reports/found").status_code, 401)

    def test_ec05_unknown_user_id_is_forbidden(self):
        self.assertEqual(self.client(999).get("/reports/found").status_code, 403)

    def test_ec06_login_check_runs_before_json_check(self):
        self.assertEqual(self.client().post("/reports/found/2/claims", data="x").status_code, 401)


class Validation(Base):
    def post_claim(self, body, item=2):
        return self.student.post(f"/reports/found/{item}/claims", json=body)

    def test_ec07_claim_detail_limits(self):
        self.assertEqual(self.post_claim({"identifying_detail": "x" * 500}).status_code, 201)
        self.assertEqual(self.post_claim({"identifying_detail": "x" * 501}).status_code, 400)
        self.assertEqual(self.post_claim({"identifying_detail": ""}).status_code, 400)
        self.assertEqual(self.post_claim({}).status_code, 400)

    def test_ec08_claim_wrong_types(self):
        for bad in ({"identifying_detail": 5}, {"identifying_detail": None},
                    {"identifying_detail": ["a"]}, ["a"], "text"):
            with self.subTest(body=bad):
                self.assertEqual(self.post_claim(bad).status_code, 400)

    def test_ec09_non_json_and_wrong_method(self):
        r = self.student.post("/reports/found/2/claims", data="a=b",
                              content_type="application/x-www-form-urlencoded")
        self.assertEqual(r.status_code, 415)
        self.assertEqual(self.student.get("/reports/found/2/claims").status_code, 405)

    def test_ec10_oversized_body_rejected(self):
        self.assertEqual(self.post_claim({"identifying_detail": "x" * 20000}).status_code, 413)

    def test_ec11_sql_text_is_stored_as_plain_text(self):
        evil = "'; DROP TABLE claims; --"
        cid = self.post_claim({"identifying_detail": evil}).json["id"]
        self.assertEqual(self.staff.get(f"/staff/claims/{cid}").json["identifying_detail"], evil)
        self.assertEqual(self.staff.get("/staff/claims").status_code, 200)

    def test_ec12_claim_target_must_be_an_available_found_item(self):
        self.assertEqual(self.post_claim({"identifying_detail": "x"}, item=1).status_code, 409)   # lost report
        self.assertEqual(self.post_claim({"identifying_detail": "x"}, item=999).status_code, 409)  # missing

    def test_ec13_review_input_and_target(self):
        cid = self.post_claim({"identifying_detail": "x"}).json["id"]
        for bad in ({"verified": "true"}, {"verified": 1}, {}, ["x"]):
            with self.subTest(body=bad):
                self.assertEqual(self.staff.post(f"/staff/claims/{cid}/review", json=bad).status_code, 400)
        self.assertEqual(self.staff.post("/staff/claims/999/review", json={"verified": True}).status_code, 409)
        self.assertEqual(self.staff.post("/staff/claims/999/handover", json={}).status_code, 409)
        self.assertEqual(self.staff.get("/staff/claims/999").status_code, 404)
        self.assertEqual(self.staff.get("/staff/claims/abc").status_code, 404)

    def test_ec14_matches_only_for_own_existing_lost_report(self):
        self.assertEqual(self.student.get("/reports/lost/2/matches").status_code, 404)   # found report id
        self.assertEqual(self.student.get("/reports/lost/999/matches").status_code, 404)
        self.assertEqual(self.other.get("/reports/lost/1/matches").status_code, 404)


class Privacy(Base):
    def test_ec15_private_detail_never_in_student_facing_or_list_responses(self):
        cid = self.student.post("/reports/found/2/claims",
                                json={"identifying_detail": "SECRET-TAG-42"}).json["id"]
        for resp in (self.student.get("/reports/found"),
                     self.student.get("/reports/lost/1/matches"),
                     self.staff.get("/staff/claims")):
            self.assertNotIn("SECRET-TAG-42", resp.get_data(as_text=True))
        self.assertIn("SECRET-TAG-42", self.staff.get(f"/staff/claims/{cid}").get_data(as_text=True))


class Matching(Base):
    def test_ec16_other_category_never_matches_and_category_is_case_sensitive(self):
        ids = [m["id"] for m in self.student.get("/reports/lost/1/matches").json]
        self.assertEqual(ids, [2])  # keys (id 3) excluded
        db = sqlite3.connect(self.db_path)
        with db:
            db.execute("INSERT INTO reports VALUES (4, 2, 'found', 'Wallet', 'Wallet', 'Library', '2026-11-16')")
        db.close()
        # Documented behaviour: 'Wallet' != 'wallet', so the capitalised item is not suggested.
        self.assertEqual([m["id"] for m in self.student.get("/reports/lost/1/matches").json], [2])

    def test_ec17_same_location_first_then_nearest_date(self):
        db = sqlite3.connect(self.db_path)
        with db:
            db.executemany("INSERT INTO reports VALUES (?, 2, 'found', 'Wallet', 'wallet', ?, ?)", [
                (10, "Cafeteria", "2026-11-16"),   # other place, same day
                (11, "Library", "2026-11-10"),     # same place, older
                (12, "Library", "2026-11-15"),     # same place, 1 day away
            ])
        db.close()
        ids = [m["id"] for m in self.student.get("/reports/lost/1/matches").json]
        self.assertEqual(ids, [2, 12, 11, 10])


class Persistence(Base):
    def test_ec18_data_survives_app_restart(self):
        cid = self.student.post("/reports/found/2/claims",
                                json={"identifying_detail": "tag"}).json["id"]
        self.staff.post(f"/staff/claims/{cid}/review", json={"verified": True})
        self.staff.post(f"/staff/claims/{cid}/handover", json={})
        restarted = self.make_app()          # new Flask app, same database file
        c = restarted.test_client()
        with c.session_transaction() as s:
            s["user_id"] = STAFF
        claims = c.get("/staff/claims").json
        self.assertEqual([(x["id"], x["status"], x["item_returned"]) for x in claims], [(cid, "approved", 1)])

    def test_ec19_init_db_is_repeatable_and_keeps_data(self):
        cid = self.student.post("/reports/found/2/claims", json={"identifying_detail": "tag"}).json["id"]
        result = self.app.test_cli_runner().invoke(args=["init-db"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(self.staff.get(f"/staff/claims/{cid}").status_code, 200)


if __name__ == "__main__":
    unittest.main()
