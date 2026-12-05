"""Tests for page serving, asset integrity and the demo sign-in (frontend_routes.py, demo_session.py).
Run from the repo root: python -m unittest test_frontend_routes -v
"""
from html.parser import HTMLParser
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from app import create_app


class LocalRefs(HTMLParser):
    """Collects local href/src values (not http, not #anchors)."""

    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src") and value and not value.startswith(("http", "#", "data:", "/demo")):
                self.refs.append(value)


class Base(unittest.TestCase):
    demo = False

    def setUp(self):
        self.tmp = TemporaryDirectory()
        path = Path(self.tmp.name) / "t.sqlite"
        config = {"DATABASE": str(path), "SECRET_KEY": "test-only", "TESTING": True}
        if self.demo:
            config["DEMO_MODE"] = True
        self.app = create_app(config)
        self.app.test_cli_runner().invoke(args=["init-db"])
        db = sqlite3.connect(path)
        with db:
            db.executemany("INSERT INTO users VALUES (?, ?)", [(1, "student"), (2, "staff"), (3, "student")])
        db.close()
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()


class Pages(Base):
    def test_fe01_home_redirects_to_student_portal(self):
        r = self.client.get("/")
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "/student"))

    def test_fe02_pages_are_served_as_html(self):
        for path, marker in (("/student", "Student Portal"), ("/staff", "Staff Portal")):
            with self.subTest(path=path):
                with self.client.get(path) as r:
                    self.assertEqual(r.status_code, 200)
                    self.assertIn("text/html", r.content_type)
                    self.assertIn(marker, r.get_data(as_text=True))

    def test_fe03_every_asset_a_page_links_to_is_served(self):
        for path in ("/student", "/staff"):
            parser = LocalRefs()
            with self.client.get(path) as page:
                parser.feed(page.get_data(as_text=True))
            self.assertTrue(parser.refs, f"{path} links to no local files")
            for ref in parser.refs:
                with self.subTest(page=path, asset=ref):
                    with self.client.get("/" + ref.lstrip("/")) as r:
                        self.assertEqual(r.status_code, 200)
                        self.assertTrue(r.content_type.startswith(("text/css", "text/javascript", "application/javascript")), r.content_type)

    def test_fe04_only_listed_files_are_served(self):
        for name in ("app.py", "lost_found_backend.py", "seed_demo.py", "README.md", "requirements.txt",
                     "student_portal_v2_student.js", "student.css", "..%2Fapp.py", "instance"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get("/" + name).status_code, 404)

    def test_fe05_student_script_never_shows_sample_data(self):
        js = (Path(__file__).parent / "student_portal_ui_student.js").read_text(encoding="utf-8")
        self.assertNotIn("DEMO_FOUND_ITEMS", js)
        self.assertNotIn("sample listings", js.lower())

    def test_fe06_api_still_requires_a_session(self):
        self.assertEqual(self.client.get("/reports/found").status_code, 401)
        self.assertEqual(self.client.get("/staff/claims").status_code, 401)


class DemoOff(Base):
    def test_fe07_demo_sign_in_does_not_exist_by_default(self):
        self.assertEqual(self.client.get("/demo").status_code, 404)
        self.assertEqual(self.client.post("/demo/login/1").status_code, 404)
        self.assertEqual(self.client.get("/reports/found").status_code, 401)


class DemoOn(Base):
    demo = True

    def test_fe08_demo_page_lists_accounts(self):
        with self.client.get("/demo") as page:
            body = page.get_data(as_text=True)
        for needle in ("DEMO MODE", "student #1", "staff #2", "student #3"):
            self.assertIn(needle, body)

    def test_fe09_student_demo_login_opens_student_api_only(self):
        r = self.client.post("/demo/login/1")
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "/student"))
        self.assertEqual(self.client.get("/reports/found").status_code, 200)
        self.assertEqual(self.client.get("/staff/claims").status_code, 403)

    def test_fe10_staff_demo_login_opens_staff_api_only(self):
        r = self.client.post("/demo/login/2")
        self.assertEqual(r.headers["Location"], "/staff")
        self.assertEqual(self.client.get("/staff/claims").status_code, 200)
        self.assertEqual(self.client.get("/reports/found").status_code, 403)

    def test_fe11_unknown_user_wrong_method_and_logout(self):
        self.assertEqual(self.client.post("/demo/login/99").status_code, 404)
        self.assertEqual(self.client.get("/demo/login/1").status_code, 405)
        self.client.post("/demo/login/1")
        self.client.post("/demo/logout")
        self.assertEqual(self.client.get("/reports/found").status_code, 401)

    def test_fe12_session_survives_page_reloads(self):
        self.client.post("/demo/login/1")
        for _ in range(3):
            with self.client.get("/student") as page:
                self.assertEqual(page.status_code, 200)
            self.assertEqual(self.client.get("/reports/found").status_code, 200)

    def test_fe13_demo_mode_requires_a_secret_key(self):
        with self.assertRaises(RuntimeError):
            create_app({"DATABASE": ":memory:", "DEMO_MODE": True, "SECRET_KEY": None})


if __name__ == "__main__":
    unittest.main()
