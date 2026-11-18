"""HTTP checks for the backpack workflow and access rules."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app import create_app


class FlaskBackendTest(unittest.TestCase):
    def test_backpack_handover(self):
        with TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite"
            app = create_app({"DATABASE": str(database), "SECRET_KEY": "test-only",
                              "TESTING": True})
            initialized = app.test_cli_runner().invoke(args=["init-db"])
            self.assertEqual(initialized.exit_code, 0, initialized.output)
            db = sqlite3.connect(database)
            try:
                with db:
                    db.executemany("INSERT INTO users VALUES (?, ?)",
                                   [(1, "student"), (2, "staff"), (3, "student")])
                    db.executemany("INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?)", [
                        (1, 1, "lost", "Backpack", "bag", "Library", "2026-11-16"),
                        (2, 2, "found", "Backpack", "bag", "Library", "2026-11-16"),
                    ])
            finally:
                db.close()

            student = app.test_client()
            other_student = app.test_client()
            staff = app.test_client()
            matches = "/reports/lost/1/matches"
            self.assertEqual(student.get(matches).status_code, 401)
            for client, user_id in ((student, 1), (staff, 2), (other_student, 3)):
                with client.session_transaction() as session:
                    session["user_id"] = user_id
            self.assertEqual(other_student.get(matches).status_code, 404)
            self.assertEqual([item["id"] for item in student.get(matches).json], [2])
            submitted = student.post("/reports/found/2/claims",
                                     json={"identifying_detail": "Blue tag inside"})
            self.assertEqual(submitted.status_code, 201)
            claim = f"/staff/claims/{submitted.json['id']}"
            self.assertEqual(student.get(claim).status_code, 403)
            self.assertEqual(staff.get(claim).json["identifying_detail"], "Blue tag inside")
            self.assertNotIn("identifying_detail", staff.get("/staff/claims").json[0])
            self.assertEqual(staff.post(claim + "/handover", json={}).status_code, 409)
            self.assertEqual(staff.post(claim + "/review", json={"verified": True}).status_code, 200)
            self.assertEqual(staff.post(claim + "/handover", json={}).status_code, 201)
            self.assertEqual(staff.post(claim + "/handover", json={}).status_code, 409)
            self.assertEqual(student.get(matches).json, [])
