# TaskFlow

TaskFlow is a project and team management platform for administrators, project managers and developers. It supports project membership, task assignments and reviews, comments, activity history, and database-backed dashboards.

| Layer | Technology |
| --- | --- |
| Frontend | Next.js App Router, React, TypeScript, responsive CSS |
| Backend | FastAPI, Pydantic, REST and OpenAPI |
| Database | MongoDB Atlas or a local replica set, using PyMongo |
| Authentication | HS256 JWTs, AES-GCM-encrypted HTTP-only session cookies, Argon2 password hashes |

## Project structure

- `Frontend/app/` contains Next.js App Router pages and layouts. Shared interface components and API types live in `Frontend/components/` and `Frontend/lib/`.
- `Backend/app/main.py` configures FastAPI, lifecycle hooks and error handlers. Feature routers in `Backend/app/routers/` own the authentication, users, projects, tasks, collaboration and analytics endpoints.
- Shared backend validation, access scopes and MongoDB operations live in `schemas.py`, `security.py`, `queries.py`, `mutations.py` and `database.py`.
- `Backend/tests/` verifies the API against isolated MongoDB databases. The published API routes remain under `/api`.

Administrators can filter team members by active status and tasks by developer. The Admin dashboard includes registered account totals by role and per-developer task breakdowns.

## Local setup

Use Python 3.12 or newer, Node.js 22 or newer, and Bash (Git Bash on Windows). Frontend and API ports default to 3000 and 8000.

### 1. Configure MongoDB

For Atlas, create a database user and allow the application host to connect in the Atlas network settings. Copy the SRV URI into `MONGODB_URI` in `Backend/.env` and set `MONGODB_DATABASE=taskflow`. URL-encode special characters in the credential components. Keep the URI in local or deployment secrets.

For a disposable local database, start the included loopback-only development replica set:

```bash
docker compose up -d database
docker compose exec database mongosh --quiet --eval 'rs.initiate({_id:"taskflow",members:[{_id:0,host:"127.0.0.1:27017"}]})'
```

Run the replica-set initialization once. Wait for it to elect a primary before provisioning the schema. The environment example points to this local replica set. Use Atlas or an authenticated MongoDB deployment for shared environments.

### 2. Install dependencies and provision the schema

From the repository root:

```bash
cp Backend/.env.example Backend/.env
cp Frontend/.env.example Frontend/.env.local
python -m venv Backend/.venv
source Backend/.venv/bin/activate
python -m pip install -r Backend/requirements.txt
python -c "import secrets; print(secrets.token_hex(32))"
(cd Frontend && npm ci)
```

On Windows, the virtual environment Python is `Backend\.venv\Scripts\python.exe`. In Git Bash, activate it with `source Backend/.venv/Scripts/activate`.

Set the generated `JWT_SECRET` in `Backend/.env`. To create a first administrator for an empty database, set `ADMIN_EMAIL` and a unique `ADMIN_PASSWORD`. The API creates the account on startup when no administrator exists. Keep `COOKIE_SECURE=true` for HTTPS deployments. For local development over plain HTTP only, set it to `false`; the setting defaults to `true` and invalid values prevent startup. Configure `FRONTEND_ORIGINS` for the exact origins you use.

The browser cookie contains an AES-GCM-encrypted JWT. Its encryption key is derived from `JWT_SECRET`; the bearer `access_token` response remains a signed JWT for API compatibility. `COOKIE_NAME`, `TOKEN_MINUTES`, and `TOKEN_ISSUER` in `Backend/.env` configure the cookie name, session length in minutes, and JWT issuer. Their defaults preserve the existing values. Invalid settings prevent startup. This encrypted-cookie format invalidates cookies from earlier versions, so users must sign in again after upgrading. Changing `JWT_SECRET` also invalidates existing cookies and JWTs.

API responses use security headers and a per-client fixed-window rate limit. Configure `RATE_LIMIT_REQUESTS` and `RATE_LIMIT_WINDOW_SECONDS` in `Backend/.env`; the defaults are 100 requests per 60 seconds. The frontend adds a CSP and frame, MIME, referrer, and permissions restrictions in `Frontend/next.config.ts`.

Run schema provisioning from the Backend directory with a MongoDB identity that can create collections and indexes and update validators:

```bash
cd Backend
python -m app.database
cd ..
```

For deployment, provision using a setup identity and use a database-scoped application identity for normal requests.

### 3. Run both applications

```bash
bash start.sh
```

On Unix, make the scripts executable with `chmod +x start.sh stop.sh` if needed. The supervisor checks configuration and ports, starts both services, and waits for their health endpoints. Logs are under `.taskflow-run/`.

- Frontend <http://localhost:3000>
- Swagger <http://127.0.0.1:8000/docs>
- OpenAPI <http://127.0.0.1:8000/openapi.json>

Stop the application with `bash stop.sh`. Stop the local MongoDB container separately with `docker compose stop database`. For manual development, run `python -m uvicorn app.main:app --reload --port 8000` from Backend and `npm run dev` from Frontend.

### Sign-in email notifications

Sign-up creates a Developer account and sends the user to the sign-in page. Sign-in requires a valid password and an active account. Successful sign-ins create a revocable session and, when SMTP is configured, queue a notification to the email stored on the account. Signing out clears the browser cookie and invalidates the corresponding server-side session.

For actual email delivery, add your SMTP provider's settings to the ignored `Backend/.env`:

```dotenv
SMTP_HOST=smtp.your-provider.example
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=your-smtp-username
SMTP_PASSWORD=your-smtp-password
SMTP_FROM=notifications@your-verified-domain.example
```

Use the sender address authorized by your provider. For implicit TLS use `SMTP_SECURITY=tls` and the provider's port, typically 465. For an unauthenticated SMTP capture server on loopback, use `SMTP_SECURITY=local` and its port. Leave `SMTP_HOST` empty to disable email delivery. Restart FastAPI after changing these settings.

On an existing database, run `python -m app.database` with the setup identity to provision the auth collections and expiry indexes before starting the updated API. Previously issued sessions require a fresh sign-in after this upgrade. The mail worker retries temporary delivery failures without asking users to sign in again.

### Optional local demo

Run `python -m app.seed` from Backend after provisioning the local replica set. The sample accounts are `demo.admin@example.com`, `demo.manager@example.com`, and `demo.developer@example.com`, with the shared password `TaskFlowDemo123!`. The seed command only accepts a loopback replica set. Imported accounts can have different credentials.

### Import an existing PostgreSQL workspace

1. Pause writes to PostgreSQL and keep its original environment file in a private location.
2. Configure `MONGODB_URI` and `MONGODB_DATABASE` for an empty destination database.
3. Run the following from Backend. The machine must have the PostgreSQL `psql` client.

```bash
python -m app.import_postgres --source-env /private/postgres.env \
  --credentials-out ../.taskflow-run/atlas-demo-credentials.json
```

Use `--psql` to supply the executable path if it is outside `PATH`. Use an existing private directory for `--credentials-out`. The importer copies a consistent source snapshot, embeds project membership, preserves IDs and relationships, and verifies collection counts. Known shared demo passwords are replaced with unique credentials. The credentials file is private and must stay outside source control. If the source has no known demo passwords, omit `--credentials-out`. Keep the PostgreSQL data until the MongoDB cutover is verified.

## Verification

The backend tests require a separate test MongoDB replica set or a disposable local development replica set. The fixture creates and drops a uniquely named database for each test. It never uses the configured application database.

```bash
cd Backend
TEST_MONGODB_URI='mongodb://127.0.0.1:27017/?replicaSet=taskflow' python -m pytest -q
cd ../Frontend
npm run lint
npm run build
```

In PowerShell, set `$env:TEST_MONGODB_URI` before running Pytest.

## Assessment artifacts

- [Backend OpenAPI JSON](Backend/doc/openapi.json) and [backend test results](Backend/doc/backend-test-results.txt)
- [Frontend lint results](Frontend/doc/frontend-lint-results.txt), [frontend build results](Frontend/doc/frontend-build-results.txt), [screenshots](docs/screenshots/), and [demonstration video](docs/taskflow-demo.mp4)
- [TaskFlow GitHub repository](https://github.com/manyamohanan57/taskflow-project-management)
