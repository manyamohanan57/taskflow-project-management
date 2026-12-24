# TaskFlow

## Overview

**TaskFlow** is a comprehensive project and team management platform designed for administrators, project managers, and developers. It enables seamless collaboration through project membership, task assignments and reviews, real-time comments, activity audit trails, and analytics-driven dashboards.

### Key Features

- **Project Management** — Create, manage, and track projects with status lifecycle (Planning → Active → On Hold → Completed)
- **Task Tracking** — Assign tasks with priorities (Low/Medium/High/Critical) and status workflow management
- **Team Collaboration** — Add comments to tasks, track activity history, view audit logs
- **Role-Based Access** — Three-tier permissions (Admin/Manager/Developer) with scoped dashboards
- **Real-Time Analytics** — Monitor project progress, task completion rates, team performance, and resource allocation
- **Session Management** — Secure authentication with encrypted cookies and JWT tokens
- **API-First Design** — RESTful API with OpenAPI documentation

### Technology Stack

| Component | Technology |
| --- | --- |
| **Frontend** | Next.js 16, React 19, TypeScript, Tailwind CSS, Lucide Icons |
| **Backend** | FastAPI 0.168, Pydantic 2.14, Python 3.12+ |
| **Database** | MongoDB 5.0+, PyMongo 4.20, Transaction Support |
| **Authentication** | HS256 JWTs, AES-GCM Encrypted Cookies, Argon2 Passwords |
| **Deployment** | Docker Compose, bash scripts |
| **Security** | CSP Headers, Rate Limiting, CORS, HTTPS Ready |

## Project Structure

### Directory Layout

```
taskflow-project-management/
├── Backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI application, lifecycle hooks, middleware
│   │   ├── database.py             # MongoDB connection, schema initialization, transactions
│   │   ├── security.py             # JWT, cookies, rate limiting, RBAC
│   │   ├── schemas.py              # Pydantic models for validation
│   │   ├── mutations.py            # Data transformation helpers
│   │   ├── models.py               # Enums and constants
│   │   ├── email_delivery.py       # SMTP email worker
│   │   └── routers/                # API endpoints
│   │       ├── auth.py             # Login, registration, profile
│   │       ├── users.py            # User management (admin)
│   │       ├── projects.py         # Project CRUD and membership
│   │       ├── tasks.py            # Task lifecycle and assignments
│   │       ├── collaboration.py    # Comments and activity logs
│   │       └── analytics.py        # Dashboard and metrics
│   ├── tests/
│   │   ├── test_api.py             # Integration tests
│   │   └── test_security_config.py # Security validation tests
│   ├── alembic/                    # Database migrations (reference)
│   ├── .env.example                # Environment variables template
│   ├── requirements.txt            # Python dependencies (40 packages)
│   └── pytest.ini                  # Test configuration
│
├── Frontend/
│   ├── app/
│   │   ├── layout.tsx              # Root layout and providers
│   │   ├── page.tsx                # Home page (redirects to /login)
│   │   ├── login/page.tsx          # Login page
│   │   ├── register/page.tsx       # Registration page
│   │   └── workspace/              # Authenticated workspace routes
│   │       ├── layout.tsx
│   │       └── [[...section]]/page.tsx  # Dynamic routing (dashboard, projects, tasks, etc.)
│   ├── components/
│   │   ├── auth.tsx                # Login/registration forms
│   │   ├── workspace.tsx           # Main workspace layout & navigation
│   │   ├── dashboard.tsx           # Dashboard metrics and task overview
│   │   ├── management.tsx          # Project, task, user, profile management views
│   │   ├── forms.tsx               # Reusable create/edit forms
│   │   └── ui.tsx                  # Shared UI components (Brand, Avatar, Badge, etc.)
│   ├── lib/
│   │   └── api.ts                  # API client, types, helpers (error handling, pagination)
│   ├── public/                     # Static assets
│   ├── .env.example                # Environment variables template
│   ├── package.json                # Dependencies (React, Next.js, Tailwind)
│   ├── tsconfig.json               # TypeScript configuration
│   ├── next.config.ts              # Security headers, CSP, API rewrites
│   └── eslint.config.mjs           # Linting rules
│
├── scripts/                        # Utility scripts
├── docs/                           # Documentation and assessment artifacts
├── compose.yaml                    # Docker Compose configuration (MongoDB)
├── start.sh                        # Start both frontend and backend
├── stop.sh                         # Stop both applications
└── README.md                       # This file
```

### Core Modules

#### Backend Architecture

**`app/main.py`** — FastAPI application entry point
- Lifespan management (startup/shutdown hooks)
- CORS middleware configuration
- Rate limiting and security headers
- Exception handlers for validation and database errors
- Bootstrap admin account initialization
- Health check endpoints

**`app/database.py`** — MongoDB data layer
- Connection pooling and replica set support
- Schema validation with JSON schema
- Automatic index creation on startup
- Multi-document transaction support
- Collections: users, projects, tasks, comments, activity_logs, auth_sessions, sign_in_emails

**`app/security.py`** — Authentication and authorization
- JWT token generation and validation (HS256)
- AES-GCM cookie encryption with derived keys
- Argon2 password hashing
- Per-IP rate limiter with sliding window
- RBAC dependency injection for protected routes
- Settings validation at startup

**`app/routers/`** — Feature-specific API endpoints
- **auth.py** — `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/me`, `/auth/profile`
- **users.py** — `/users`, `/users/{id}`, user management (admin only)
- **projects.py** — `/projects`, `/projects/{id}`, membership management
- **tasks.py** — `/tasks`, `/tasks/{id}`, status transitions, assignment workflows
- **collaboration.py** — `/tasks/{id}/comments`, `/tasks/{id}/activity`
- **analytics.py** — `/dashboard`, team and project metrics

#### Frontend Architecture

**`components/workspace.tsx`** — Main application shell
- Auth state management with `/api/auth/me` endpoint
- Responsive sidebar navigation with mobile overlay
- Role-based menu items (Team members for admins only)
- Logout functionality
- Breadcrumb navigation

**`components/dashboard.tsx`** — Analytics and overview
- Task status breakdown (Pending, In Progress, In Review, Completed)
- Priority distribution chart
- Team member performance metrics
- Recent tasks table
- Overdue task tracking

**`components/management.tsx`** — CRUD views
- ProjectsView — List and filter projects
- ProjectDetail — Project details, member management
- TasksView — Task list with filtering and sorting
- TaskDetail — Task details, status transitions, assignment
- UsersView — Team member management (admin)
- ProfileView — User profile and account settings

**`lib/api.ts`** — Unified API client layer
- Generic fetch wrapper with error handling
- Type definitions (User, Task, Project, Dashboard, Comment, Activity)
- Pagination helper (`fetchAllPages`)
- Error recovery with field-level validation messages
- Status transition validation per role
- Utility functions (date formatting, initials, role mapping)

## Getting Started

### Prerequisites

- **Python** 3.12 or newer
- **Node.js** 22 or newer
- **Docker & Docker Compose** (for MongoDB)
- **Git Bash** (on Windows) or native Bash
- **MongoDB** 5.0+ (local replica set or MongoDB Atlas)

### Database Setup

#### Option A: Local MongoDB Replica Set (Development)

The project includes a Docker Compose configuration for a local, ephemeral MongoDB replica set:

```bash
# Start the MongoDB container
docker compose up -d database

# Initialize the replica set (run once)
docker compose exec database mongosh --quiet --eval 'rs.initiate({_id:"taskflow",members:[{_id:0,host:"127.0.0.1:27017"}]})'

# Verify initialization
docker compose exec database mongosh --quiet --eval 'rs.status()' | grep '"state"'

# Stop MongoDB
docker compose stop database

# Remove MongoDB container and volume
docker compose down -v
```

The environment default points to `mongodb://127.0.0.1:27017/?replicaSet=taskflow`. Wait for the primary to elect before provisioning schema.

#### Option B: MongoDB Atlas (Production)

1. Create a MongoDB Atlas cluster at [atlas.mongodb.com](https://www.mongodb.com/cloud/atlas)
2. Create a database user with strong password
3. Allow your application IP in Network Access settings
4. Copy the SRV URI (e.g., `mongodb+srv://user:pass@cluster.mongodb.net/?retryWrites=true&w=majority`)
5. URL-encode special characters in username/password
6. Store securely in `Backend/.env` as `MONGODB_URI`
7. Set `MONGODB_DATABASE=taskflow`

### Installation & Configuration

#### 1. Clone and navigate to the repository

```bash
cd taskflow-project-management
```

#### 2. Backend setup

```bash
# Copy environment template
cp Backend/.env.example Backend/.env

# Create Python virtual environment
python -m venv Backend/venv
source Backend/venv/bin/activate          # On macOS/Linux
# OR
Backend\venv\Scripts\activate             # On Windows CMD
# OR
source Backend/venv/Scripts/activate      # On Windows Git Bash

# Install dependencies
python -m pip install --upgrade pip
pip install -r Backend/requirements.txt

# Generate a secure JWT secret
python -c "import secrets; print(secrets.token_hex(32))"
```

Edit `Backend/.env` with the generated secret:

```env
JWT_SECRET=<paste-your-generated-secret-here>
MONGODB_URI=mongodb://127.0.0.1:27017/?replicaSet=taskflow
MONGODB_DATABASE=taskflow
COOKIE_SECURE=false                        # Set to true for HTTPS/production
FRONTEND_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=YourSecurePassword123!
```

**Configuration Reference:**
- `JWT_SECRET` — 32+ character random string (use `secrets.token_hex(32)`)
- `MONGODB_URI` — Connection string with replica set
- `COOKIE_SECURE` — `true` for HTTPS, `false` for local development
- `ADMIN_EMAIL` / `ADMIN_PASSWORD` — Bootstrap admin account (created on first startup)
- `TOKEN_MINUTES` — Session duration (default: 120)
- `RATE_LIMIT_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` — Rate limiting (default: 100 req/60 sec)

#### 3. Database schema provisioning

```bash
# From the Backend directory
python -m app.database

# This will:
# - Connect to MongoDB
# - Create collections (users, projects, tasks, comments, activity_logs)
# - Create indexes for query performance
# - Set up JSON schema validation
# - Create auth storage collections
```

#### 4. Frontend setup

```bash
# Navigate to Frontend directory
cd Frontend

# Copy environment template
cp .env.example .env.local

# Install dependencies (uses exact versions from package-lock.json)
npm ci

# Return to root
cd ..
```

**Frontend Environment:**
```env
BACKEND_URL=http://127.0.0.1:8000
```

#### 5. Verify Installation

```bash
# Backend: Check if it starts without errors
cd Backend
python -m uvicorn app.main:app --reload --port 8000
# You should see: "Uvicorn running on http://127.0.0.1:8000"
# Press Ctrl+C to stop

# Frontend: In a new terminal, check if it builds
cd Frontend
npm run build
npm run lint
cd ..
```

## Running the Application

### Quick Start (Automated)

```bash
# From the repository root
bash start.sh
```

The script will:
- Validate configuration and port availability
- Start the backend FastAPI server on port 8000
- Start the frontend Next.js server on port 3000
- Display health check status
- Log output to `.taskflow-run/`

Access the application:
- **Frontend:** http://localhost:3000
- **Backend API:** http://127.0.0.1:8000
- **API Documentation:** http://127.0.0.1:8000/docs
- **OpenAPI Schema:** http://127.0.0.1:8000/openapi.json

### Manual Start (Development)

**Terminal 1 — Backend:**

```bash
cd Backend
source venv/bin/activate                   # Activate virtual environment
python -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Frontend:**

```bash
cd Frontend
npm run dev                                 # Starts on http://localhost:3000
```

The `--reload` flag enables auto-restart on file changes. The frontend will hot-reload on save.

### Stop the Application

**Automated:**
```bash
bash stop.sh
```

**Manual:**
- Press `Ctrl+C` in each terminal
- Stop MongoDB: `docker compose stop database`

### Demo Credentials (Optional)

To populate the database with sample data:

```bash
cd Backend
python -m app.seed
cd ..
```

Demo accounts:
- **Admin:** demo.admin@example.com / TaskFlowDemo123!
- **Manager:** demo.manager@example.com / TaskFlowDemo123!
- **Developer:** demo.developer@example.com / TaskFlowDemo123!

**Note:** The seed command only works with a local replica set.

### Features & Configuration

### Authentication & Security

TaskFlow implements a multi-layered security architecture:

**JWT & Cookies:**
- Tokens signed with HS256 algorithm
- Browser cookies encrypted with AES-GCM (derived from JWT_SECRET)
- HTTP-only, Secure, SameSite=Strict flags
- Configurable expiration (default: 120 minutes)
- Automatic session invalidation on logout

**Password Security:**
- Argon2 hashing with per-user salt
- Strong password validation (minimum 8 characters)
- Secure password reset mechanisms

**Network Security:**
- Content Security Policy (CSP) headers
- CORS validation for cross-origin requests
- Rate limiting (100 requests/60 seconds per IP)
- X-Frame-Options: DENY (clickjacking protection)
- HSTS enforcement (1 year max-age)
- Referrer-Policy: no-referrer

**Role-Based Access Control (RBAC):**
- **Admin** — Full system access, user management, all dashboards
- **Manager** — Project creation, team management, task approval
- **Developer** — Task assignment, work progress updates

### Email Notifications (Optional)

The application can send sign-in email notifications when SMTP is configured. By default, email is disabled.

#### Enabling Email

Edit `Backend/.env`:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=notifications@your-domain.com
```

**Provider Examples:**

**Gmail:**
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=<app-specific-password>
SMTP_FROM=your-email@gmail.com
```
*Note:* Enable 2FA and generate an app-specific password at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)

**SendGrid:**
```env
SMTP_HOST=smtp.sendgrid.net
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=apikey
SMTP_PASSWORD=SG.your-sendgrid-api-key
SMTP_FROM=noreply@your-domain.com
```

**Microsoft Office 365:**
```env
SMTP_HOST=smtp.office365.com
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=your-email@company.com
SMTP_PASSWORD=your-password
SMTP_FROM=your-email@company.com
```

**Implicit TLS (port 465):**
```env
SMTP_HOST=smtp.your-provider.com
SMTP_PORT=465
SMTP_SECURITY=tls
SMTP_USERNAME=username
SMTP_PASSWORD=password
SMTP_FROM=sender@domain.com
```

Restart FastAPI after changing email settings:

```bash
# Kill the existing process and re-run
bash stop.sh
bash start.sh
```

#### Disabling Email

Leave `SMTP_HOST` empty to disable email delivery:

```env
SMTP_HOST=
```

### Analytics & Dashboard

The dashboard provides real-time insights:

- **Project Metrics** — Total projects, status distribution, completion percentage
- **Task Metrics** — Breakdown by status (Pending/In Progress/In Review/Completed)
- **Overdue Tracking** — Tasks past their due date
- **Team Performance** — Per-developer task completion and progress
- **Priority Distribution** — Visual breakdown of task priorities
- **Recent Activity** — Latest tasks and updates

## Testing & Verification

### Backend Tests

The backend includes integration tests that verify API endpoints against an isolated MongoDB database.

**Run tests:**

```bash
cd Backend

# Set test database URI (using local replica set)
export TEST_MONGODB_URI='mongodb://127.0.0.1:27017/?replicaSet=taskflow'
# On Windows PowerShell:
$env:TEST_MONGODB_URI='mongodb://127.0.0.1:27017/?replicaSet=taskflow'

# Run tests
python -m pytest -v

# Run specific test file
python -m pytest tests/test_api.py -v

# Run with coverage
python -m pytest --cov=app tests/
```

**Test Files:**
- `tests/test_api.py` — Integration tests for all API endpoints
- `tests/test_security_config.py` — Security settings and authentication validation

### Frontend Tests

```bash
cd Frontend

# Lint TypeScript and JSX
npm run lint

# Build for production
npm run build

# Check for type errors
npx tsc --noEmit
```

### Manual Testing Checklist

- [ ] User registration and login
- [ ] Dashboard loads with correct metrics
- [ ] Create a new project with team members
- [ ] Create tasks and assign to developers
- [ ] Update task status (developer workflow)
- [ ] Add comments to tasks
- [ ] Verify activity logs
- [ ] Test role-based access (try admin-only features)
- [ ] Rate limiting (send 100+ requests in 60 seconds)
- [ ] Email notifications (if SMTP configured)

## Migration from PostgreSQL

If migrating from an existing TaskFlow PostgreSQL deployment:

```bash
cd Backend

# 1. Ensure MongoDB is provisioned
python -m app.database

# 2. Run import command
python -m app.import_postgres \
  --source-env /path/to/old/.env \
  --credentials-out ../.taskflow-run/migration-credentials.json

# 3. Verify data integrity
# Check collection counts and sample data before decommissioning PostgreSQL
```

**Parameters:**
- `--source-env` — Path to old PostgreSQL environment file
- `--credentials-out` — JSON file to store new credentials (optional)
- `--psql` — Path to psql executable if not in PATH

## Deployment

### Docker Deployment

TaskFlow can be containerized for production deployment:

```dockerfile
# Backend Dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY Backend/requirements.txt .
RUN pip install -r requirements.txt
COPY Backend/app ./app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```dockerfile
# Frontend Dockerfile
FROM node:22-alpine
WORKDIR /app
COPY Frontend/package*.json ./
RUN npm ci
COPY Frontend .
RUN npm run build
CMD ["npm", "start"]
```

### Environment Setup for Production

**Backend (`Backend/.env`):**
```env
# Database
MONGODB_URI=mongodb+srv://user:pass@cluster.mongodb.net/?retryWrites=true&w=majority
MONGODB_DATABASE=taskflow_prod

# Security
JWT_SECRET=<64-char-random-secret>
COOKIE_SECURE=true
TOKEN_MINUTES=480

# CORS & Origins
FRONTEND_ORIGINS=https://app.example.com

# Rate Limiting
RATE_LIMIT_REQUESTS=1000
RATE_LIMIT_WINDOW_SECONDS=60

# Email (required for production)
SMTP_HOST=smtp.sendgrid.net
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=apikey
SMTP_PASSWORD=SG.xxx
SMTP_FROM=notifications@example.com
```

**Frontend (`.env.production`):**
```env
BACKEND_URL=https://api.example.com
```

### Health Checks

Both services provide health endpoints:

```bash
# Backend health
curl http://127.0.0.1:8000/

# Frontend health (at /api/health via rewrite)
curl http://localhost:3000/health
```

Expected responses:
- Backend: HTTP 200 with JSON
- Frontend: HTTP 200 (proxied to backend)

## Troubleshooting

### Backend fails to start

**Error:** `RuntimeError: Initialize MongoDB with python -m app.database`

**Solution:** Provision the database schema:
```bash
cd Backend
python -m app.database
```

**Error:** `RuntimeError: Provision authentication storage with python -m app.database`

**Solution:** Re-run database provisioning after upgrading.

### Frontend cannot reach backend

**Error:** `ApiError: Unable to complete the request (429/503)`

**Solutions:**
1. Verify backend is running: `curl http://127.0.0.1:8000/`
2. Check `BACKEND_URL` in `Frontend/.env.local`
3. Verify CORS origins in `Backend/.env`
4. Check rate limit settings

### MongoDB connection fails

**Error:** `pymongo.errors.ServerSelectionTimeoutError`

**Solutions:**
1. Verify MongoDB is running: `docker compose ps database`
2. Check `MONGODB_URI` in `Backend/.env`
3. Verify replica set is initialized: `docker compose exec database mongosh --eval 'rs.status()'`
4. For Atlas: Verify IP whitelist and credentials

### Tests fail with database error

**Error:** `pymongo.errors.OperationFailure: not master`

**Solution:** Ensure replica set is initialized and elected a primary:
```bash
docker compose exec database mongosh --eval 'rs.status()' | grep primary
```

## Documentation & Resources

- **API Documentation:** http://localhost:8000/docs (Swagger UI)
- **OpenAPI Schema:** http://localhost:8000/openapi.json
- **Backend Code:** `Backend/app/`
- **Frontend Code:** `Frontend/app/` and `Frontend/components/`
- **Database Schema:** `Backend/alembic/versions/`

## Contributing

1. Fork the repository
2. Create a feature branch
3. Run tests and linting before committing
4. Submit a pull request

## License

TaskFlow is open source. See LICENSE file for details.

## Support

For issues and questions:
1. Check the troubleshooting section above
2. Review API logs: `cat .taskflow-run/atlas-api.log`
3. Check test results: `Backend/doc/backend-test-results.txt`
4. File an issue on GitHub: [TaskFlow Issues](https://github.com/manyamohanan57/taskflow-project-management/issues)
- [TaskFlow GitHub repository](https://github.com/manyamohanan57/taskflow-project-management)
