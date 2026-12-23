# TaskFlow

TaskFlow is a full-stack project and team management platform for administrators, project managers and developers. It supports project membership, task assignments and reviews, collaboration, activity history, and database-backed dashboards. The task workspace provides a project-filtered list and a status board, with role-appropriate task updates and a separate comments/history view.

## Architecture

| Layer | Technology |
| --- | --- |
| Web application | Next.js App Router, React, TypeScript, responsive CSS, Lucide icons |
| API | FastAPI, Pydantic, REST, Swagger/OpenAPI |
| Persistence | PostgreSQL, SQLAlchemy 2 |
| Authentication | HS256 JWT, HTTP-only session cookie, Argon2 password hashes |
| Tests | Pytest and FastAPI TestClient |

## Prerequisites

- Python 3.12 or newer (the supplied dependency versions were installed using Python 3.14).
- Node.js 22 or newer and npm.
- PostgreSQL 17 or a compatible supported PostgreSQL version.
- Bash on Linux, macOS, WSL or Git Bash on Windows.
- Ports 3000 (frontend), 8000 (API), and 5432 (PostgreSQL) available.

## Local setup

### 1. Prepare the database

Create a PostgreSQL database named `taskflow` and a restricted login role named `taskflow` that owns the database. For a local PostgreSQL installation, execute the following in psql as a database administrator, replacing the password.

```sql
CREATE ROLE taskflow LOGIN PASSWORD 'change-me';
CREATE DATABASE taskflow OWNER taskflow;
```

Alternatively, with Docker running, set `POSTGRES_PASSWORD` in your shell and run `docker compose up -d database`. Use the same password in the database URL, URL-encoding special characters.

### 2. Configure the application

From the repository root:

```bash
cp Backend/.env.example Backend/.env
cp Frontend/.env.example Frontend/.env.local
python -m venv Backend/.venv
source Backend/.venv/bin/activate
python -m pip install -r Backend/requirements.txt
python -c "import secrets; print(secrets.token_hex(32))"
cd Frontend && npm ci && cd ..
```

On Windows PowerShell activate the environment with `Backend\.venv\Scripts\Activate.ps1`, or execute `Backend\.venv\Scripts\python.exe -m pip install -r Backend\requirements.txt` directly. Copy the env files using `Copy-Item`.

Edit `Backend/.env` and configure `DATABASE_URL`, `JWT_SECRET` (use the generated value), `ADMIN_EMAIL`, and `ADMIN_PASSWORD`. The initial administrator is created on the first API startup when no administrator exists. `FRONTEND_ORIGINS` contains the allowed browser origins. Use `COOKIE_SECURE=true` when serving the application over HTTPS.

The frontend uses the same-origin Next.js API rewrite to reach the backend; `BACKEND_URL` configures its upstream address.

### 3. Run both applications

```bash
bash start.sh
```

On a Unix checkout ensure the scripts are executable (`chmod +x start.sh stop.sh`), then use `./start.sh`. The supervisor performs configuration and port checks, starts both services, waits for the health endpoints, and keeps the services running in the background. Logs are available in `.taskflow-run/backend.log` and `.taskflow-run/frontend.log`.

- Frontend: http://127.0.0.1:3000
- Swagger API: http://127.0.0.1:8000/docs
- OpenAPI JSON: http://127.0.0.1:8000/openapi.json

Stop the application with `./stop.sh` (or `bash stop.sh`). Its local authenticated control socket requests the supervisor to terminate the child process groups and remove its PID state. PostgreSQL may be stopped separately using `docker compose stop database` if the included Compose service is used.

For individual manual development sessions, run `python -m uvicorn app.main:app --port 8000` from `Backend` using the activated virtual environment, and `npm run dev` from `Frontend`.

### Optional demonstration workspace

With the database configured, run from the Backend directory:

```bash
python -m app.seed
```

The seed creates illustrative projects and tasks. All demo accounts use `TaskFlowDemo123!` and are intended for local evaluation only. Use a disposable database for demos.

| Role | Email |
| --- | --- |
| Administrator | demo.admin@example.com |
| Project manager | demo.manager@example.com |
| Developer | demo.developer@example.com |

## Roles and workflow

Administrators register and manage users, create/edit/delete projects, assign managers and developers, and view workspace statistics. Managers see their assigned projects, create and manage tasks, set priority and dates, review submissions and comment. Developers see their own assigned tasks, update progress, submit for review and comment.

Task statuses are Pending → In Progress → In Review → Completed. Managers can approve reviewed work or request changes. Developers can return work in progress to pending. Overdue tasks are incomplete tasks whose due date has passed. The backend derives every relevant object scope from the authenticated user and checks project membership when assigning tasks. Attempting to access another person's private task returns 404.

## Database schema and indexes

See [database design](docs/database-schema.md) and [PostgreSQL schema](docs/schema.sql) for entities, relations and indexing decisions. Alembic applies the versioned schema migration on startup. You can also run `python -m alembic upgrade head` from Backend before starting the API. Database constraints enforce foreign keys, role/status/priority enumerations, date ordering and membership uniqueness. Password hashes are omitted from API response schemas.

## Tests and production build

```bash
cd Backend
python -m pytest -q
cd ../Frontend
npm run lint
npm run build
```

Automated backend tests use an isolated in-memory SQLite database with foreign-key enforcement so they are repeatable and independent of the configured PostgreSQL data. The normal application uses PostgreSQL.

## API documentation

Swagger UI groups APIs into Authentication, Users, Projects, Tasks, Collaboration and Analytics. Sign in through `POST /api/auth/login` and use the returned access token in Swagger's Bearer authorization or the session cookie.

## Assessment artifacts

- Source repository: [TaskFlow GitHub repository](https://github.com/manyamohanan57/taskflow-project-management)
- [Database design](docs/database-schema.md)
- [Assessment checklist](docs/assessment-checklist.md)
- [Backend test results](docs/backend-test-results.txt), [frontend lint results](docs/frontend-lint-results.txt), and [frontend production build results](docs/frontend-build-results.txt)
- [Browser and PostgreSQL verification](docs/browser-verification.md)
- [OpenAPI JSON](docs/openapi.json)
- [Screenshots](docs/screenshots/) and [application demonstration video](docs/taskflow-demo.mp4)
- Environment examples and pinned dependency manifests are included.
