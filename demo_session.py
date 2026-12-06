"""DEMO sign-in for classroom demos and testing. NOT real authentication.

It is registered only when the environment variable FLASK_DEMO_MODE is set to 1.
Without it these routes do not exist (404). It has no passwords, so never enable it
on a real deployment. A real login must still be added by the team before real use.
"""
from html import escape
import sqlite3

from flask import Blueprint, abort, current_app, redirect, session

demo = Blueprint("demo", __name__, url_prefix="/demo")


def _users():
    db = sqlite3.connect(current_app.config["DATABASE"])
    try:
        return db.execute("SELECT id, role FROM users ORDER BY id").fetchall()
    finally:
        db.close()


@demo.get("")
def demo_home():
    buttons = "".join(
        f'<form method="post" action="/demo/login/{uid}">'
        f'<button id="login-{uid}" type="submit">Sign in as {escape(role)} #{uid}</button></form>'
        for uid, role in _users()
    ) or "<p>No users yet. Run: python seed_demo.py</p>"
    return (
        "<!doctype html><meta charset='utf-8'><title>Demo sign-in</title>"
        "<body style='font-family:sans-serif;max-width:560px;margin:40px auto'>"
        "<h1>Demo sign-in</h1>"
        "<p><strong>DEMO MODE:</strong> this is not real authentication. "
        "Use it only for classroom demos.</p>"
        f"{buttons}"
        "<form method='post' action='/demo/logout'><button id='logout' type='submit'>Sign out</button></form>"
        "<style>form{margin:8px 0}button{padding:8px 14px;font-size:15px}</style></body>"
    )


@demo.post("/login/<int:user_id>")
def demo_login(user_id):
    role = dict(_users()).get(user_id)
    if role is None:
        abort(404)
    session.clear()
    session["user_id"] = user_id
    return redirect("/staff" if role == "staff" else "/student")


@demo.post("/logout")
def demo_logout():
    session.clear()
    return redirect("/demo")
