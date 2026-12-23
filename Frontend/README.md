# TaskFlow frontend

The Next.js App Router provides login and registration, role-specific dashboards, projects, tasks, task detail and collaboration, team administration, and a profile page. The UI uses responsive CSS and Lucide icons.

## Local development

From this directory, copy .env.example to .env.local, then install and start the frontend.

```bash
npm ci
npm run dev
```

Configure BACKEND_URL in .env.local to point to the FastAPI service; the default is http://127.0.0.1:8000. The frontend uses a same-origin API rewrite and authenticated session cookie.

Run npm run lint for static checks and npm run build for the production build. See the [root README](../README.md) for PostgreSQL, complete setup, test instructions, and the combined start/stop scripts.
