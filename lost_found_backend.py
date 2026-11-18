"""Campus lost and found workflow. Run this file to verify the demo."""
import sqlite3

SCHEMA = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    role TEXT NOT NULL CHECK (role IN ('student', 'staff'))
);
CREATE TABLE reports (
    id INTEGER PRIMARY KEY,
    reporter_id INTEGER NOT NULL REFERENCES users(id),
    kind TEXT NOT NULL CHECK (kind IN ('lost', 'found')),
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    location TEXT NOT NULL,
    item_date TEXT NOT NULL
);
CREATE TABLE claims (
    id INTEGER PRIMARY KEY,
    found_report_id INTEGER NOT NULL REFERENCES reports(id),
    student_id INTEGER NOT NULL REFERENCES users(id),
    identifying_detail TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by INTEGER REFERENCES users(id)
);
CREATE TABLE handovers (
    found_report_id INTEGER PRIMARY KEY REFERENCES reports(id),
    claim_id INTEGER NOT NULL UNIQUE REFERENCES claims(id),
    staff_id INTEGER NOT NULL REFERENCES users(id),
    returned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class ReportRepository:
    """Load item reports and matching candidates from SQLite."""

    def __init__(self, db):
        self.db = db

    def find_lost_report(self, student_id, report_id):
        return self.db.execute(
            "SELECT * FROM reports WHERE id = ? AND kind = 'lost' AND reporter_id = ?",
            (report_id, student_id),
        ).fetchone()

    def match_candidates(self, lost):
        return self.db.execute(
            """
            SELECT id, title, category, location, item_date,
                   location = ? AS same_location,
                   ABS(julianday(item_date) - julianday(?)) AS date_distance
            FROM reports
            WHERE kind = 'found' AND category = ?
              AND id NOT IN (SELECT found_report_id FROM handovers)
            """,
            (lost["location"], lost["item_date"], lost["category"]),
        ).fetchall()

    def available_items(self):
        return self.db.execute(
            """
            SELECT id, title, category, location, item_date FROM reports
            WHERE kind = 'found' AND id NOT IN (SELECT found_report_id FROM handovers)
            ORDER BY item_date DESC, id
            """
        ).fetchall()


def rank_by_location_and_date(candidates):
    """Prioritize the same location, then the nearest date and lowest ID."""
    return sorted(candidates, key=lambda item: (
        -item["same_location"],
        item["date_distance"] is not None,
        item["date_distance"],
        item["id"],
    ))


class CampusLostAndFound:
    def __init__(self, db, matching_strategy=rank_by_location_and_date):
        self.db = db
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.reports = ReportRepository(db)
        self.matching_strategy = matching_strategy

    def require_role(self, actor_id, role):
        actor = self.db.execute(
            "SELECT role FROM users WHERE id = ?", (actor_id,)
        ).fetchone()
        if actor is None or actor["role"] != role:
            raise PermissionError(f"Only a {role} can perform this action.")

    def suggest_matches(self, student_id, lost_report_id):
        self.require_role(student_id, "student")
        lost = self.reports.find_lost_report(student_id, lost_report_id)
        if lost is None:
            raise ValueError("Select one of your own lost reports.")
        ranked = self.matching_strategy(self.reports.match_candidates(lost))
        public_fields = ("id", "title", "category", "location", "item_date")
        return [{field: item[field] for field in public_fields} for item in ranked]

    def submit_claim(self, student_id, found_report_id, detail):
        self.require_role(student_id, "student")
        if not detail.strip():
            raise ValueError("Enter a private identifying detail.")
        with self.db:
            result = self.db.execute(
                """
                INSERT INTO claims (found_report_id, student_id, identifying_detail)
                SELECT id, ?, ? FROM reports
                WHERE id = ? AND kind = 'found'
                  AND id NOT IN (SELECT found_report_id FROM handovers)
                """,
                (student_id, detail.strip(), found_report_id),
            )
            if result.rowcount != 1:
                raise ValueError("The found item is unavailable.")
            return result.lastrowid

    def claim_for_review(self, staff_id, claim_id):
        self.require_role(staff_id, "staff")
        return self.db.execute(
            "SELECT * FROM claims WHERE id = ?", (claim_id,)
        ).fetchone()

    def review_claim(self, staff_id, claim_id, verified):
        self.require_role(staff_id, "staff")
        status = "approved" if verified else "rejected"
        with self.db:
            result = self.db.execute(
                """
                UPDATE claims SET status = ?, reviewed_by = ?
                WHERE id = ? AND status = 'pending'
                  AND found_report_id NOT IN (SELECT found_report_id FROM handovers)
                """,
                (status, staff_id, claim_id),
            )
            if result.rowcount != 1:
                raise ValueError("The claim is unavailable for review.")

    def record_handover(self, staff_id, claim_id):
        self.require_role(staff_id, "staff")
        with self.db:
            result = self.db.execute(
                """
                INSERT INTO handovers (found_report_id, claim_id, staff_id)
                SELECT found_report_id, id, ? FROM claims
                WHERE id = ? AND status = 'approved'
                ON CONFLICT(found_report_id) DO NOTHING
                """,
                (staff_id, claim_id),
            )
            if result.rowcount != 1:
                raise ValueError("Handover requires an approved claim and an unreturned item.")


def expect_error(error_type, action, *args):
    try:
        action(*args)
    except error_type:
        return
    raise AssertionError(f"Expected {error_type.__name__} from {action.__name__}")


def run_demo():
    with sqlite3.connect(":memory:") as db:
        backend = CampusLostAndFound(db)
        db.executescript(SCHEMA)
        db.executemany(
            "INSERT INTO users VALUES (?, ?)", [(1, "student"), (2, "staff")]
        )
        db.executemany(
            "INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (1, 1, "lost", "Black backpack", "bag", "Library", "2026-11-16"),
                (2, 2, "found", "Black backpack", "bag", "Library", "2026-11-16"),
                (3, 2, "found", "Grey backpack", "bag", "Cafeteria", "2026-11-15"),
                (4, 2, "found", "Keys", "keys", "Library", "2026-11-16"),
            ],
        )
        db.commit()

        assert [row["id"] for row in backend.suggest_matches(1, 1)] == [2, 3]
        rejected = backend.submit_claim(1, 2, "Red tag")
        backend.review_claim(2, rejected, verified=False)
        expect_error(ValueError, backend.record_handover, 2, rejected)

        claim = backend.submit_claim(1, 2, "Blue initials stitched inside")
        expect_error(PermissionError, backend.claim_for_review, 1, claim)
        expect_error(ValueError, backend.record_handover, 2, claim)
        assert backend.claim_for_review(2, claim)["identifying_detail"] == (
            "Blue initials stitched inside"
        )
        backend.review_claim(2, claim, verified=True)
        expect_error(PermissionError, backend.record_handover, 1, claim)
        backend.record_handover(2, claim)
        expect_error(ValueError, backend.record_handover, 2, claim)
        expect_error(ValueError, backend.submit_claim, 1, 2, "New claim")
        assert [row["id"] for row in backend.suggest_matches(1, 1)] == [3]
        assert db.execute("SELECT COUNT(*) FROM handovers").fetchone()[0] == 1
    print("Passed: matching, claim privacy, approval, handover, and duplicate prevention.")


if __name__ == "__main__":
    run_demo()
