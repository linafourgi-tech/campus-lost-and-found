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

**Important:** Run the automated tests in a new PowerShell window, separate from the window where you started the application with Demo Mode enabled.

Demo Mode is enabled in the application window using:

```powershell
$env:FLASK_DEMO_MODE = "1"
```

This environment variable applies only to the current PowerShell window. Some automated tests check that Demo Mode is disabled by default. If you run those tests in the same window while `FLASK_DEMO_MODE` is still set to `1`, two tests may fail because Demo Mode remains enabled.

To avoid this:

1. Open a new PowerShell window.
2. Navigate to the project folder.
3. Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

4. Run the automated tests:

```powershell
python -m unittest -v test_flask_backend test_api_cases test_edge_cases test_staff_claims test_report_routes test_frontend_routes
```

**Expected result:** 62 tests pass.

Alternatively, if you want to use the same PowerShell window, disable Demo Mode before running the tests:

```powershell
Remove-Item Env:FLASK_DEMO_MODE -ErrorAction SilentlyContinue
```

Demo Mode should remain disabled in production.

To run the backend directly:

```powershell
python lost_found_backend.py
```

## Files
`app.py` (Flask app), `lost_found_backend.py` (workflow and database), `report_routes.py` (report creation),
`frontend_routes.py` (serves the pages), `demo_session.py` (demo sign-in), `student_portal_ui_student_portal.html` (+ `.css`, `.js`) and
`staff.html` (+ `.css`, `.js`) are the screens in use. The `student_portal_v2_*` files and the `.zip` and ` (1)` copies are not used by the application.
