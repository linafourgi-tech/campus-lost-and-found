"""Flask interface for the Campus Lost and Found backend."""
from pathlib import Path
import sqlite3

import click
from flask import Blueprint, Flask, g, jsonify, request, session

from lost_found_backend import CampusLostAndFound, SCHEMA
from demo_session import demo
from frontend_routes import frontend
from report_routes import add_report_routes


def create_app(config=None):
    app = Flask(__name__)
    routes = Blueprint("lost_found", __name__)
    app.config.from_prefixed_env()
    app.config.setdefault("DATABASE", str(Path(app.instance_path) / "lost_found.sqlite"))
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    if config:
        app.config.update(config)
    if app.config.get("DEMO_MODE") and not app.config.get("SECRET_KEY"):
        raise RuntimeError("DEMO_MODE needs a session key. Set FLASK_SECRET_KEY first.")

    def backend():
        if "backend" not in g:
            g.backend = CampusLostAndFound(sqlite3.connect(app.config["DATABASE"]))
        return g.backend

    @app.teardown_appcontext
    def close_database(error):
        if "backend" in g:
            g.pop("backend").db.close()

    @app.cli.command("init-db")
    def init_db():
        Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
        schema = SCHEMA.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS ")
        backend().db.executescript(schema)
        click.echo("Database initialized.")

    @routes.before_request
    def require_session():
        if type(session.get("user_id")) is not int:
            return jsonify(error="Sign in first."), 401

    @routes.errorhandler(PermissionError)
    def forbidden(error):
        return jsonify(error=str(error)), 403

    # Accept JSON only on write routes so cross-origin HTML forms cannot trigger them.
    @routes.before_request
    def require_json_for_writes():
        if request.method == "POST" and not request.is_json:
            return jsonify(error="Send an application/json request."), 415

    @routes.get("/reports/found")
    def found_items():
        service = backend()
        service.require_role(session["user_id"], "student")
        rows = service.reports.available_items()
        return jsonify([dict(row) for row in rows])

    @routes.get("/reports/lost/<int:report_id>/matches")
    def matches(report_id):
        try:
            rows = backend().suggest_matches(session["user_id"], report_id)
        except ValueError:
            return jsonify(error="Lost report not found."), 404
        return jsonify([dict(row) for row in rows])

    @routes.post("/reports/found/<int:report_id>/claims")
    def submit_claim(report_id):
        data = request.get_json()
        detail = data.get("identifying_detail") if isinstance(data, dict) else None
        if not isinstance(detail, str) or not 1 <= len(detail.strip()) <= 500:
            return jsonify(error="Enter an identifying detail of 1–500 characters."), 400
        try:
            claim_id = backend().submit_claim(session["user_id"], report_id, detail)
        except ValueError as error:
            return jsonify(error=str(error)), 409
        return jsonify(id=claim_id, status="pending"), 201

    @routes.get("/staff/claims")
    def list_claims():
        service = backend()
        service.require_role(session["user_id"], "staff")
        rows = service.db.execute(
            """
            SELECT claims.id, claims.found_report_id, claims.status, reports.title,
                   EXISTS (
                       SELECT 1 FROM handovers
                       WHERE handovers.found_report_id = claims.found_report_id
                   ) AS item_returned
            FROM claims JOIN reports ON claims.found_report_id = reports.id
            ORDER BY claims.id DESC
            """
        )
        return jsonify([dict(row) for row in rows])

    @routes.get("/staff/claims/<int:claim_id>")
    def claim_detail(claim_id):
        claim = backend().claim_for_review(session["user_id"], claim_id)
        if claim is None:
            return jsonify(error="Claim not found."), 404
        return jsonify(dict(claim))

    @routes.post("/staff/claims/<int:claim_id>/review")
    def review(claim_id):
        data = request.get_json()
        verified = data.get("verified") if isinstance(data, dict) else None
        if type(verified) is not bool:
            return jsonify(error="Set verified to true or false."), 400
        try:
            backend().review_claim(session["user_id"], claim_id, verified)
        except ValueError as error:
            return jsonify(error=str(error)), 409
        return jsonify(status="approved" if verified else "rejected")

    @routes.post("/staff/claims/<int:claim_id>/handover")
    def handover(claim_id):
        try:
            backend().record_handover(session["user_id"], claim_id)
        except ValueError as error:
            return jsonify(error=str(error)), 409
        return jsonify(status="returned"), 201
        
    add_report_routes(routes, backend)
    app.register_blueprint(routes)
    app.register_blueprint(frontend)
    if app.config.get("DEMO_MODE"):  # off by default; see demo_session.py
        app.register_blueprint(demo)

    return app