# Employee Leave Management System

Two independently runnable Flask applications:

| App | Folder | Port | Role |
|-----|--------|------|------|
| REST API | `api_app` | 5000 | Business logic, SQLite database, JWT authentication, caching |
| Client | `client_app` | 5001 | Browser UI (Jinja + Bootstrap + jQuery AJAX), server-side session, CSRF, proxy to the API |

The browser only talks to the client app. The client calls the API server-side and keeps the JWT in the Flask session (a signed, HttpOnly cookie). The token never reaches JavaScript, HTML or URLs.

## Features

- Roles: **Admin** and **Employee**
- Employee: dashboard summary, create / view / edit (Pending only) / cancel (Pending only) own leave requests
- Admin: view all requests, filter by status / date range / employee, employee history, approve or reject Pending requests with an optional comment
- JWT authentication, role-based access control, ownership checks (other employees' request IDs return 404)
- Server-side validation (types, dates, lengths, unknown fields rejected)
- Response caching with version-based invalidation (`X-Cache: HIT/MISS` header)
- Rotating log files for both apps
- CSRF protection on every state-changing client route
- Consistent JSON error responses (400, 401, 403, 404, 500, 503)

## Prerequisites

- Windows PowerShell, Python 3.10+ (tested on 3.14), Git
- No database server needed (SQLite is used)

## Setup (Windows PowerShell)

### 1. API

```powershell
cd api_app
py -m venv venv
venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

Generate two different secrets and put them in `.env` as `SECRET_KEY` and `JWT_SECRET_KEY`:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Create the database tables:

```powershell
$env:FLASK_APP = "run.py"
python -m flask db upgrade
```

Run:

```powershell
python run.py
```

Health check: http://127.0.0.1:5000/api/health

### 2. Client

```powershell
cd client_app
py -m venv venv
venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
```

Put a generated secret in `.env` as `SECRET_KEY`, then:

```powershell
python run.py
```

Open http://127.0.0.1:5001/ (start the API first, then the client).

If PowerShell blocks script activation, run once:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`

## Admin account and seed data

No credentials are committed. Create the admin interactively (you choose the password):

```powershell
cd api_app
venv\Scripts\Activate.ps1
$env:FLASK_APP = "run.py"
python -m flask create-admin
python -m flask create-employee
```

Or create a demo set in one command (admin, two employees, four sample requests). You choose one password for all three accounts; the command is safe to re-run:

```powershell
python -m flask seed-demo
```

Demo accounts: `admin@example.com`, `emp1@example.com`, `emp2@example.com`.

## Environment variables

| Variable | App | Purpose |
|----------|-----|---------|
| `SECRET_KEY` | both | Flask secret (sessions, CSRF) |
| `JWT_SECRET_KEY` | api | JWT signing key |
| `DATABASE_URL` | api | Database URI (default: SQLite file) |
| `JWT_EXPIRES_MINUTES` | api | Token lifetime |
| `CACHE_TTL_SECONDS` | api | Cache timeout |
| `API_BASE_URL` | client | API address |
| `SESSION_COOKIE_SECURE` | client | `true` when served over HTTPS |
| `SESSION_MINUTES` | client | Session lifetime |
| `LOG_LEVEL` | both | Logging level |

Secrets are read from `.env`, which is git-ignored. Only `.env.example` is committed.

## Business rules

- An Employee can read, edit or cancel only their own requests. Other employees' request IDs return 404.
- Employees can edit or cancel only **Pending** requests.
- Employees cannot send `status` or `admin_comment` on create or update (400, field not allowed).
- Only an Admin can approve or reject, and only **Pending** requests. A decided request cannot be changed again by anyone (no exception is defined).
- `end_date` must not be before `start_date`; dates use `YYYY-MM-DD`.
- Admins cannot create, edit or cancel leave requests.

## API reference

Base URL: `http://127.0.0.1:5000/api`. Send `Authorization: Bearer <token>` on all routes except login and health.

| Method | Path | Role | Description |
|--------|------|------|-------------|
| GET | `/health` | public | Health check |
| POST | `/auth/login` | public | Returns `access_token` and `user` |
| GET | `/auth/me` | any | Current user |
| GET | `/leaves` | any | List (employee: own, admin: all). Filters: `status`, `from_date`, `to_date`, `employee_id` (admin only) |
| GET | `/leaves/summary` | any | Counts by status |
| POST | `/leaves` | Employee | Create (`leave_type`, `start_date`, `end_date`, `reason`) |
| GET | `/leaves/<id>` | any | Get one (employee: own only) |
| PUT / PATCH | `/leaves/<id>` | Employee | Update own Pending request |
| DELETE | `/leaves/<id>` | Employee | Cancel own Pending request |
| PATCH | `/leaves/<id>/decision` | Admin | `status` (Approved / Rejected) and optional `admin_comment` |

Leave types: Casual, Sick, Annual, Unpaid, Other.

Error format:

```json
{"error": "bad_request", "message": "Validation failed.", "errors": {"end_date": "End date must not be before start date."}}
```

## Client routes

| Route | Purpose |
|-------|---------|
| `/`, `/login`, `/dashboard` | Pages (the dashboard depends on the role) |
| `POST /login`, `POST /logout` | AJAX auth |
| `/ajax/leaves...` | Proxy routes to the API; session required; CSRF token required on non-GET |

## Caching

- Implementation: Flask-Caching with `SimpleCache` (in-process, development). For production use Redis or Memcached (`CACHE_TYPE=RedisCache`) so the cache is shared between workers.
- Cached reads: `GET /api/leaves` and `GET /api/leaves/summary`.
- TTL: 60 seconds (`CACHE_TTL_SECONDS`).
- Key scoping: `leaves:list:v<version>:u<user_id>:<status>|<employee_id>|<from>|<to>`. The user id is part of the key, so one employee never receives another's cached data.
- Invalidation: create, update, cancel, approve and reject bump the version key, so every cached list and summary is refreshed on the next read.
- Not cached: login responses, tokens and any authentication data.
- Every cached response carries `X-Cache: HIT` or `MISS`.

Demonstration (run `.\scripts\demo_api.ps1` while the API is running). Expected output:

```
1st read      : MISS
2nd read      : HIT
after create  : MISS
read again    : HIT
other user    : MISS
cache after decision : MISS
```

## Logging

Both apps log to the console and to rotating files (1 MB per file, 5 backups kept): `api_app/logs/api.log` and `client_app/logs/client.log`. Log files are git-ignored.

| Event | Level | Example content |
|-------|-------|-----------------|
| Authentication | INFO / WARNING | login success (user id, role), login failure |
| Authorization | WARNING | denied privileged action, ownership violation (actor id, request id, route) |
| Business activity | INFO | leave created / updated / cancelled / approved / rejected (request id, actor id) |
| Errors | ERROR | unexpected exceptions with stack trace; clients receive a generic message |
| Lifecycle | INFO | startup, testing flag, database scheme, cache type and TTL |

Passwords, hashes, tokens, session cookies and secret keys are never logged.

## Security notes

- Passwords are hashed (Werkzeug); the hash is never returned by the API.
- The JWT is stored only in the Flask session cookie (signed, HttpOnly, SameSite=Lax) and is never sent to JavaScript, HTML or URLs. The cookie is signed, not encrypted; for production, use server-side session storage such as Flask-Session with Redis.
- CSRF token on all POST / PUT / PATCH / DELETE client requests.
- The API enforces roles and ownership independently of the client.
- Unknown request fields are rejected, so status cannot be injected on create or update.
- Expired or invalid tokens clear the session and redirect to login.
- HTTP on localhost is for local development only. Deploy behind HTTPS and set `SESSION_COOKIE_SECURE=true`.
- Debug mode is off by default. For development only: `$env:FLASK_DEBUG = "1"`.
- CORS is not enabled: the browser only talks to the client app.

## Testing

```powershell
.\run_tests.ps1
```

This runs both suites with their own virtual environments and saves the output to `docs/test_results.txt`. Each app can also be tested on its own (`python -m pytest -v` inside `api_app` or `client_app`). No server needs to be running.

- The API suite runs against a real, isolated in-memory SQLite database (nothing is mocked). It asserts status codes, JSON and stored database state.
- The client suite replaces only the HTTP call to the API (`call_api`), because the API is already tested against the real database.
- Every test starts with a fresh database and cache, so tests are independent and repeatable.

| Required area | Test files |
|---------------|------------|
| Authentication / session | `api_app/tests/test_auth.py`, `client_app/tests/test_pages_auth.py` |
| API CRUD / validation | `api_app/tests/test_leaves.py`, `test_validation.py`, `test_models.py` |
| Role security / ownership | `api_app/tests/test_leaves.py`, `test_permissions_db.py` |
| Client routes / AJAX / CSRF | `client_app/tests/test_pages_auth.py`, `test_ajax_proxy.py`, `test_csrf_client_security.py` |
| Cache invalidation | `api_app/tests/test_leaves.py` (caching section) |

## Evidence

Screenshots are in `docs/screenshots/` and the test output is in `docs/test_results.txt`.

## Project structure

```
leave_management/
  api_app/      app/{config,extensions,models,errors,cli,logging_config,routes,services,utils}  tests/  migrations/
  client_app/   app/{config,api_client,auth,routes,logging_config,templates,static}  tests/
  scripts/      demo_api.ps1
  docs/         test_results.txt, screenshots/
  run_tests.ps1
  README.md
```
