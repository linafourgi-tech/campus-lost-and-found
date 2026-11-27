from datetime import date

from flask import jsonify, request, session

CATEGORIES = {"Electronics", "Bags & Backpacks", "IDs & Cards", "Keys",
              "Wallets", "Books & Notes", "Clothing & Accessories", "Other"}


def add_report_routes(routes, backend):
    def create(kind):
        service = backend()
        user = service.db.execute(
            "SELECT role FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if user is None or (kind == "lost" and user["role"] != "student"):
            raise PermissionError("Only a student can report a lost item.")

        data = request.get_json()
        if not isinstance(data, dict):
            return jsonify(error="Send a JSON object."), 400

        fields = {}
        for name in ("title", "location"):
            value = data.get(name)
            if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
                return jsonify(error=f"Enter a {name} of 1–100 characters."), 400
            fields[name] = value.strip()

        if data.get("category") not in CATEGORIES:
            return jsonify(error="Choose a valid category."), 400

        try:
            item_date = date.fromisoformat(data.get("item_date"))
        except (TypeError, ValueError):
            return jsonify(error="Enter the date as YYYY-MM-DD."), 400
        if item_date > date.today():
            return jsonify(error="The date cannot be in the future."), 400

        with service.db:
            result = service.db.execute(
                "INSERT INTO reports (reporter_id, kind, title, category, location, item_date) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (session["user_id"], kind, fields["title"], data["category"],
                 fields["location"], item_date.isoformat()),
            )
        return jsonify(id=result.lastrowid, kind=kind), 201

    @routes.post("/reports/lost")
    def create_lost():
        return create("lost")

    @routes.post("/reports/found")
    def create_found():
        return create("found")