from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app import create_app


class StaffClaimsTest(unittest.TestCase):

    def test_staff_claims_workflow(self):
        with TemporaryDirectory() as directory:
            database = Path(directory) / "test.sqlite"

            app = create_app({
                "DATABASE": str(database),
                "SECRET_KEY": "test-only",
                "TESTING": True
            })

            result = app.test_cli_runner().invoke(args=["init-db"])
            self.assertEqual(result.exit_code, 0, result.output)

            db = sqlite3.connect(database)
            try:
                with db:
                    db.executemany(
                        "INSERT INTO users VALUES (?, ?)",
                        [(1, "student"), (2, "staff")]
                    )

                    db.executemany(
                        "INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?)",
                        [
                            (1, 1, "lost", "Backpack", "bag", "Library", "2026-11-16"),
                            (2, 2, "found", "Backpack", "bag", "Library", "2026-11-16"),
                            (3, 2, "found", "Wallet", "black", "Library", "2026-11-16")
                        ]
                    )
            finally:
                db.close()

            student = app.test_client()
            staff = app.test_client()

            with student.session_transaction() as session:
                session["user_id"] = 1

            with staff.session_transaction() as session:
                session["user_id"] = 2

            # Submit two claims
            first = student.post(
                "/reports/found/2/claims",
                json={"identifying_detail": "Blue tag inside"}
            )

            second = student.post(
                "/reports/found/3/claims",
                json={"identifying_detail": "Small keychain"}
            )

            self.assertEqual(first.status_code, 201)
            self.assertEqual(second.status_code, 201)

            claim1 = f"/staff/claims/{first.json['id']}"
            claim2 = f"/staff/claims/{second.json['id']}"

            # Test loading claims
            response = staff.get("/staff/claims")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.json), 2)

            # Test opening details
            details = staff.get(claim1)
            self.assertEqual(details.status_code, 200)
            self.assertEqual(
                details.json["identifying_detail"],
                "Blue tag inside"
            )

            # Test approving
            approved = staff.post(
                claim1 + "/review",
                json={"verified": True}
            )
            self.assertEqual(approved.status_code, 200)
            self.assertEqual(approved.json["status"], "approved")

            # Test rejecting
            rejected = staff.post(
                claim2 + "/review",
                json={"verified": False}
            )
            self.assertEqual(rejected.status_code, 200)
            self.assertEqual(rejected.json["status"], "rejected")

            # Test handover
            handover = staff.post(claim1 + "/handover", json={})
            self.assertEqual(handover.status_code, 201)
            self.assertEqual(handover.json["status"], "returned")


if __name__ == "__main__":
    unittest.main()
