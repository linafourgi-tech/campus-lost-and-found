"""Serves the student and staff HTML pages and their CSS/JS from the repository folder.

Only the files named below are served, so source code and the database are never exposed.
"""
from flask import Blueprint, abort, current_app, redirect, send_from_directory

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


@frontend.get("/")
def home():
    return redirect("/student")


@frontend.get("/student")
def student_page():
    return send_from_directory(current_app.root_path, PAGES["student"])


@frontend.get("/staff")
def staff_page():
    return send_from_directory(current_app.root_path, PAGES["staff"])


@frontend.get("/<name>")
def asset(name):
    if name not in ASSETS:
        abort(404)
    return send_from_directory(current_app.root_path, name)
