"""Role 6: fills an EMPTY database with fictional demo users and reports.

Usage (after `python -m flask --app app init-db`):  python seed_demo.py
It refuses to touch a database that already has users, so it cannot overwrite real data.
Users: 1 and 3 are students, 2 is staff. Categories and locations match the report form.
"""
from pathlib import Path
import sqlite3
import sys

DB = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("instance") / "lost_found.sqlite"

USERS = [(1, "student"), (2, "staff"), (3, "student")]
REPORTS = [  # id, reporter_id, kind, title, category, location, item_date
    (1, 1, "lost", "Black backpack", "Bags & Backpacks", "Main Library", "2026-11-26"),
    (2, 3, "found", "Black laptop backpack", "Bags & Backpacks", "Main Library", "2026-11-26"),
    (3, 3, "found", "Grey backpack", "Bags & Backpacks", "Cafeteria", "2026-11-25"),
    (4, 3, "found", "Car keys", "Keys", "Student Center", "2026-11-26"),
]

if not DB.exists():
    sys.exit(f"{DB} not found. Run: python -m flask --app app init-db")
db = sqlite3.connect(DB)
if db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
    sys.exit("Database already has users; nothing changed.")
with db:
    db.executemany("INSERT INTO users VALUES (?, ?)", USERS)
    db.executemany("INSERT INTO reports VALUES (?, ?, ?, ?, ?, ?, ?)", REPORTS)
print(f"Seeded {len(USERS)} users and {len(REPORTS)} reports into {DB}.")
