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


class LinkFinder(HTMLParser):
    """Finds the Switch Account link: (href, class, id)."""

    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("id") == "switchAccountLink":
            self.found.append((a.get("href"), a.get("class"), a.get("id")))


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


PAGES = ("student_portal_ui_student_portal.html", "staff.html")


class SwitchAccount(Base):
    def page(self, name):
        return (Path(__file__).parent / name).read_text(encoding="utf-8")

    def test_fe14_old_student_session_controls_are_gone(self):
        html = self.page("student_portal_ui_student_portal.html")
        js = self.page("student_portal_ui_student.js")
        for needle in ("studentIdInput", "applySessionBtn", "Set Session", "Student ID", "apiBaseInput"):
            with self.subTest(needle=needle):
                self.assertNotIn(needle, html)
                self.assertNotIn(needle, js)
        self.assertNotIn("X-Student-Id", js)

    def test_fe15_both_pages_have_a_switch_account_link_to_demo(self):
        for name in PAGES:
            with self.subTest(page=name):
                parser = LinkFinder()
                parser.feed(self.page(name))
                self.assertEqual(parser.found, [("/demo", "btn btn-secondary hidden", "switchAccountLink")])

    def test_fe16_link_is_hidden_when_demo_mode_is_off(self):
        for path in ("/student", "/staff"):
            with self.subTest(page=path), self.client.get(path) as r:
                parser = LinkFinder()
                parser.feed(r.get_data(as_text=True))
                self.assertEqual(parser.found, [("/demo", "btn btn-secondary hidden", "switchAccountLink")])
        self.assertEqual(self.client.head("/demo").status_code, 404)
        for name in ("student_portal_ui_student.js", "staff.js"):
            self.assertNotIn("/demo", self.page(name))   # no probe request, so no 404 in the browser console


class SwitchAccountDemo(Base):
    demo = True

    def test_fe17_demo_page_is_reachable_and_link_is_visible_when_enabled(self):
        self.assertEqual(self.client.head("/demo").status_code, 200)
        for path in ("/student", "/staff"):
            with self.subTest(page=path), self.client.get(path) as r:
                parser = LinkFinder()
                parser.feed(r.get_data(as_text=True))
                self.assertEqual(parser.found, [("/demo", "btn btn-secondary", "switchAccountLink")])

    def test_fe18_switching_accounts_replaces_the_session_each_time(self):
        def roles():
            return (self.client.get("/reports/found").status_code, self.client.get("/staff/claims").status_code)
        self.client.post("/demo/login/1")
        self.assertEqual(roles(), (200, 403))          # student
        self.client.get("/demo")                         # Switch Account link target
        self.client.post("/demo/login/2")
        self.assertEqual(roles(), (403, 200))          # staff
        self.client.post("/demo/login/3")
        self.assertEqual(roles(), (200, 403))          # another student
        with self.client.session_transaction() as s:
            self.assertEqual(s["user_id"], 3)


if __name__ == "__main__":
    unittest.main()
