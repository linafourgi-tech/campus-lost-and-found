"""Role 6: fills an EMPTY database with fictional demo users and reports.

Usage (after `python -m flask --app app init-db`):  python seed_demo.py
It refuses to touch a database that already has users, so it cannot overwrite real data.
Users: 1, 3 = students; 2 = staff. Login (Role 3/4/5) must set session["user_id"] to one of these IDs.
"""
from pathlib import Path
import sqlite3
import sys

DB = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("instance") / "lost_found.sqlite"

USERS = [(1, "student"), (2, "staff"), (3, "student")]
REPORTS = [  # id, reporter_id, kind, title, category, location, item_date
    (1, 1, "lost", "Black backpack", "bag", "Library", "2026-11-16"),
    (2, 3, "found", "Black backpack", "bag", "Library", "2026-11-16"),
    (3, 3, "found", "Grey backpack", "bag", "Cafeteria", "2026-11-15"),
    (4, 3, "found", "Car keys", "keys", "Library", "2026-11-16"),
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
