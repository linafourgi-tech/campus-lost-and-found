"""Serves the student and staff HTML pages and their CSS/JS from the repository folder.

Only the files named below are served, so source code and the database are never exposed.
"""
import re
from pathlib import Path

from flask import Blueprint, Response, abort, current_app, redirect, send_from_directory

frontend = Blueprint("frontend", __name__)

PAGES = {
    "student": "student_portal_ui_student_portal.html",
    "staff": "staff.html",
}
ASSETS = {
    "student_portal_ui_student.css",
    "student_portal_ui_student.js",
    "staff.css",
    "staff.js",
}


def _page(name):
    """Return a page; the Switch Account link is shown only when demo sign-in is enabled."""
    html = (Path(current_app.root_path) / name).read_text(encoding="utf-8")
    if current_app.config.get("DEMO_MODE"):
        html = re.sub(r'(id="switchAccountLink" class="[^"]*?) hidden"', r'\1"', html)
    return Response(html, mimetype="text/html")


@frontend.get("/")
def home():
    return redirect("/student")


@frontend.get("/student")
def student_page():
    return _page(PAGES["student"])


@frontend.get("/staff")
def staff_page():
    return _page(PAGES["staff"])


@frontend.get("/<name>")
def asset(name):
    if name not in ASSETS:
        abort(404)
    return send_from_directory(current_app.root_path, name)
