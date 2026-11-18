# Flask Backend Setup

Install the dependencies with `python -m pip install -r requirements.txt`. Create the SQLite tables with `python -m flask --app app init-db`. Run the seeded HTTP workflow checks with `python -m unittest test_flask_backend`. Tests create a temporary database and inject login sessions using Flask's test client.

The routes use the existing SQLite backend. Before using them in the shared app, configure a generated `FLASK_SECRET_KEY`, connect the team's login flow, and set `session["user_id"]` server-side when authentication succeeds. The reporting teammate owns report creation. The current branch provides JSON routes, and the interface teammates own the HTML screens.

| Request | Input |
|---|---|
| GET /reports/found | Student session |
| GET /reports/lost/<report_id>/matches | Student session and own lost report ID |
| POST /reports/found/<report_id>/claims | Student session and JSON with identifying_detail |
| GET /staff/claims | Staff session |
| GET /staff/claims/<claim_id> | Staff session |
| POST /staff/claims/<claim_id>/review | Staff session and JSON with verified set to true or false |
| POST /staff/claims/<claim_id>/handover | Staff session and an empty JSON object |
