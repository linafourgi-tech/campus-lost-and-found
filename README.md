# Campus Lost and Found
SWE307 term project for campus lost and found reporting, matching, and verified handover.

## Run it on Windows (PowerShell)

```powershell
git clone https://github.com/linafourgi-tech/campus-lost-and-found.git
cd campus-lost-and-found
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:FLASK_SECRET_KEY = "type-any-long-random-text-here"
$env:FLASK_DEMO_MODE = "1"
python -m flask --app app init-db
python seed_demo.py
python -m flask --app app run
```

If PowerShell refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process Bypass` first and activate again.
The two `$env:` lines only last for the current PowerShell window. Repeat them if you open a new window.

Then open **http://127.0.0.1:5000/demo** and press a sign-in button:

| Button | Opens |
|---|---|
| student #1 (owner of the seeded lost backpack, report 1) | Student portal: http://127.0.0.1:5000/student |
| student #3 | Student portal |
| staff #2 | Staff portal: http://127.0.0.1:5000/staff |

Use `Sign out` on the /demo page to switch accounts. To start again with fresh data, stop the server (Ctrl+C), delete the `instance` folder, and repeat `init-db` and `seed_demo.py`.

## Demo mode is not a real login
`FLASK_DEMO_MODE=1` adds the /demo sign-in page. It has no passwords and is meant only for classroom demos and testing.
Without that variable the page does not exist and every API route answers 401 until a real login sets the session.
A real login still has to be added before any real use.

## Run the tests
```powershell
python -m unittest -v test_flask_backend test_api_cases test_edge_cases test_staff_claims test_report_routes test_frontend_routes
python lost_found_backend.py
```

## Files
`app.py` (Flask app), `lost_found_backend.py` (workflow and database), `report_routes.py` (report creation),
`frontend_routes.py` (serves the pages), `demo_session.py` (demo sign-in), `student_portal_ui_student_portal.html` (+ `.css`, `.js`) and
`staff.html` (+ `.css`, `.js`) are the screens in use. The `student_portal_v2_*` files and the `.zip` and ` (1)` copies are not used by the application.
