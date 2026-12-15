# RuralRise — complete premium edition
Sports Event Discovery Platform for Rural Players

## 1. Project overview
RuralRise helps rural sports players discover upcoming competitions, venues, eligibility and official registration procedures. It uses the approved Midnight Navy (#101820), Electric Lime (#C7F83D), Soft Grey (#EDF0E9) and White (#FFFFFF) design, with custom inline SVG sports graphics. No external image libraries or frontend build tools are needed.

There are three roles, all using one email/password login:
- Player: self-register, search and filter upcoming competitions, read event details, follow the official registration procedure.
- Publisher (PE Teacher or Organizer): receive an individual account from Admin, publish/edit/delete their own events, view their previous events.
- Admin: sign in using the email/password configured in `.env`, create contributor accounts and monitor/remove events.

Registration and payments for sporting events are external to RuralRise. This release does not include participant capacity management, an internal waiting list, scouts, ID verification, email verification or password recovery by email. The homepage explains the platform; the event directory is available after player login.

## 2. File structure
```
RuralRise_Premium/
  INSTRUCTIONS.md
  .gitignore
  backend/
    app.py                  Flask routes, authentication, authorization, validation
    db.py                   MongoDB connection and indexes
    .env.example            Configuration template (no real credentials)
    requirements.txt        Runtime Python dependencies
    requirements-dev.txt    Additional testing dependencies
    check_connection.py     Verify Atlas connection and indexes
    test_app.py             Mock database workflow tests
  frontend/
    templates/
      base.html             Shared header/footer
      home.html             Homepage
      player.html           Player event directory
      admin.html            Admin dashboard
      teacher.html          Contributor dashboard
      login.html            Email login, show/hide password
      register.html         Player signup
      teacher_account.html  Create contributor
      event_form.html       Publish/edit event
      event_details.html    Official event information
      change_password.html  Password changes
      error.html            Error page
    static/
      css/bootstrap.min.css Local Bootstrap CSS
      css/style.css         Shared premium theme and form styles
      css/site-premium.css  Home/Admin/Contributor design
      css/player-premium.css Player design
      js/main.js            Form checks and password visibility
```

## 3. Windows setup (VS Code PowerShell)
1. Extract the ZIP into a **new folder**. Keep your current project as a backup. Do not overwrite its .env or database blindly.
2. Open the extracted `RuralRise_Premium` folder in VS Code. Install Python 3.11 or 3.12 if needed (https://www.python.org/downloads/).
3. Open Terminal > New Terminal, and run one command at a time:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```
If `py` is unavailable but `python` works, replace `py` with `python`. If you already created `.env`, do not run Copy-Item again. Keep the generated secret private. Using the full virtual environment Python path avoids changing execution policy.

## 4. MongoDB Atlas configuration
1. Sign into https://cloud.mongodb.com/ and choose your cluster.
2. In Database Access, create or reuse a dedicated database user with readWrite access to the selected project database (including index creation). Do not reuse your website admin password.
3. Under Network Access/IP Access List, add your current public IP. Restrict access where possible. Do not expose the development server or use a publicly accessible database without strong credentials and appropriate permissions.
4. In the cluster's Connect > Drivers dialog, choose Python and copy the official connection URI. Replace the password placeholder with your database password; percent-encode reserved characters in the password (for example, @ becomes %40). Do not share your URI.
5. To try this release without affecting your existing project, use a new database name such as `ruralrise_premium`. The database and indexes are created when the app starts. No MySQL or SQL commands are needed. If you want to reuse existing records, read section 7 first.

## 5. Configure backend/.env
Open the copied `.env` file and replace all placeholders with your own values:
```
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=CHANGE_ME_admin_password
SECRET_KEY=CHANGE_ME_random_secret_key
MONGODB_URI=mongodb+srv://USERNAME:PASSWORD@YOUR_CLUSTER.mongodb.net/?retryWrites=true&w=majority
MONGODB_DB=ruralrise_premium
COOKIE_SECURE=0
```
- ADMIN_EMAIL: email you enter on the common login page. Use your chosen email address, not a username such as `admin`.
- ADMIN_PASSWORD: strong unique admin password, 8–128 characters. Replace the placeholder.
- SECRET_KEY: the random secret from section 3 (at least 32 characters).
- MONGODB_URI: real Atlas connection URI from section 4. Use a newly rotated password if it was previously shared or exposed.
- MONGODB_DB: name of your database. The default in `.env.example` is `ruralrise_premium`.
- COOKIE_SECURE: 0 for localhost HTTP. Use 1 with a properly deployed HTTPS site.

Never commit or share `.env`. The ZIP contains only `.env.example`. There are no preset accounts, real secrets or sample events in the actual app.

## 6. Run the website
From the `backend` folder:
```powershell
.\.venv\Scripts\python.exe check_connection.py
.\.venv\Scripts\python.exe app.py
```
The first command should report that MongoDB is connected and indexes are ready. The second starts Flask. Open http://127.0.0.1:5000 in your browser. Do not use VS Code Live Server to open Flask templates. Stop Flask with Ctrl+C and rerun `app.py` after backend changes.

## 7. Existing database migration (optional)
This archive is integrated from the earlier project archive, not a copy of your current VS Code files. Its user records use `email` (lowercase), `name`, `role`, `institution`, `password_hash` and `created_at`. The contributor role is stored as `teacher`. Existing events use `teacher_id` (ObjectId), `title`, `sport`, `event_date`, `event_time`, `venue`, `district`, `organizer`, `eligibility`, `deadline`, `description`, `registration_details`, `registration_url`, `source_url` and `created_at`.

For a fresh database, skip this section. For an existing database, first make a backup/export of your data and verify the fields and date format (YYYY-MM-DD, time HH:MM) match. Preserve each user's `_id` so their event ownership is not lost. In Atlas, look at the users collection and its Indexes tab:
- Existing unique `email_1` index: keep it if it works with the existing records.
- Old accounts containing only `username` cannot log in by email. Assign each such account its actual unique lowercase email using Atlas, preserving its `_id` and password hash. Do not invent email addresses or delete accounts merely to fix the index. For old contributor accounts, preserving `_id` is particularly important.
- If there is an obsolete unique non-sparse username index (often `username_1`), it conflicts with multiple new email-only accounts. After backup and after checking that the old app is no longer relying on it, remove **only that index**, not the collection or documents, in Atlas's Indexes tab. The app deliberately stops instead of silently deleting this index.
- If a non-unique email index exists, resolve duplicates (including case differences), then replace that index with a unique email index. The app can create a partial unique email index for a fresh database without indexing legacy records with no email. If an existing unique non-sparse email index rejects updates, resolve all missing/duplicate emails before rebuilding it.
- If your previous agent used a different environment key, set `ADMIN_EMAIL` in the new `.env`. `ADMIN_USERNAME` is not used by this release.

Do not point this app at a database with unverified schemas. The simplest safe test is using the new database name and keeping the old database unchanged.

## 8. First demonstration
1. Login with your configured Admin email/password. Create a contributor account with a unique email address and strong temporary password. Share these credentials privately; the contributor can change their password.
2. Logout and login with the contributor account. Click Add event and fill the fields with an upcoming event date and a deadline from today through the event date. Only use real official links when publishing real events.
3. Logout, register a player using a different email, and login. Search by event name, venue or organizer; filter by sport and district. Open the event to read the official registration procedure.
4. Check that another contributor cannot edit/delete the first contributor's event. Admin can remove any event. Players cannot access administrative routes.
5. Deadline rule: events are visible through 11:59 PM IST on the registration deadline day. Once the date passes, the backend excludes them from the player directory and denies player access to their details. They remain in MongoDB and appear as Expired in the contributor/admin views. Events with a past event date show Completed. Reload a page to refresh the date-based listing; no background scheduler is required.

## 9. Technology and code guide
HTML + CSS + Bootstrap + JavaScript form the frontend. Python Flask handles requests and renders Jinja templates. PyMongo communicates with MongoDB Atlas. Werkzeug hashes passwords. Flask sessions remember login roles; server-side role checks guard each protected route and a CSRF token protects submitted forms. The project uses HTML forms, not a separate REST API. The admin login is configured in `.env`, not stored in the users collection.

`create_app()` builds the application. `register()` creates players; `login()` checks credentials and redirects to the correct dashboard; `create_teacher()` creates contributor accounts; `create_event()` validates and inserts events; `edit_event()` and `delete_event()` check ownership; `player_dashboard()` queries upcoming open events; `event_details()` shows registration instructions. `db.py` initializes a reusable MongoClient and indexes. `today()` calculates the current date in IST. Database dates are ISO strings, which sort chronologically.

To change colours, edit the shared variables in `style.css` and the `--rr-ink`, `--rr-lime`, `--rr-paper` values in both premium CSS files; some inline SVGs and related accent shades also use literal colours, so update them consistently. The approved original palette is retained in this release.

## 10. Troubleshooting and tests
- `ModuleNotFoundError`: install requirements using the same virtual environment Python used to run Flask.
- `ServerSelectionTimeoutError`: check network, current Atlas IP access, URI, DNS and TLS.
- `OperationFailure`: check Atlas database user/password and readWrite/index permissions.
- `DuplicateKeyError` or legacy index warning: see section 7; do not drop your users collection.
- Login fails: ensure the email is lowercase in the database, the correct `.env` is in backend, and password is correct. Password hashes are not recoverable plaintext.
- No events: check the current date, deadline, filters and database name.
- Port 5000 in use: stop the previous Flask process before starting this one.

Optional automated tests (use a temporary in-memory mock database, not Atlas):
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest -v test_app
```

This package was assembled from the earlier working-source archive and the selected premium templates. Python syntax and offline Jinja template rendering were checked. The runtime dependency installation was unavailable in the packaging environment, so the Flask integration tests and live Atlas connection have not been run for this combined release. Run the commands above locally. The Flask development server is for local development only; production deployment needs HTTPS, a production WSGI server and additional security/operational review.
