# TaskFlow verification record

## Environment

- Windows local development workspace, Node.js and Python 3.14.
- PostgreSQL 17.12 (isolated demonstration database for the refreshed UI), using the SQLAlchemy PostgreSQL dialect and Alembic migration.
- Next.js production build checked separately from the live browser development server.

## Live browser workflow

| Check | Result |
|---|---|
| Login and registration pages render | Pass |
| Administrator signs in, views workspace analytics and team members | Pass |
| Administrator creates a project and assigns a manager and developer | Pass |
| Project details display the assigned team and dates | Pass |
| Project manager signs in and creates a task with a priority, assignment and deadline | Pass |
| Task list and status board show the same scoped work items | Pass |
| Project filter applies to both task views | Pass |
| Manager's inline edit action opens the populated task form | Pass |
| Developer signs in and sees the assigned task | Pass |
| Developer starts the task through the inline status control, posts a comment and submits for review | Pass |
| Project manager approves the review and changes the task to Completed | Pass |
| Task detail displays the comment, activity history, actors and timestamps | Pass |
| Updated analytics reflect the completed work | Pass |
| Profile and Swagger API documentation render | Pass |
| Mobile dashboard, task list and status board fit a 390 px viewport without horizontal page overflow | Pass |
| Final project/member selection, task search and task pagination | Pass |
| Priority filter, overdue filter, due-date sorting and clear filters in the task list | Pass |
| Browser JavaScript errors during the end-to-end workflow | None observed |

The 21 screenshots in `screenshots/` were captured from the refreshed application using synthetic, database-backed demonstration records in a separate verification database. The MP4 captures the live desktop workflow involving all three roles, including the list and status board.

## Run and stop check

`start.sh` was executed in Git Bash on Windows. Both health checks passed (`GET /health` returned `{"status":"healthy"}` and the frontend login page returned HTTP 200). `stop.sh` stopped the two application services; no listener remained on ports 3000 or 8000 and the supervisor PID-state file was removed. A subsequent run of `start.sh` restored both services successfully.

After configuration of a PostgreSQL database and installation of the pinned dependencies, follow the README to reproduce the same workflow. The temporary PostgreSQL binary installation, runtime logs and database contents are local verification materials and are excluded from the source ZIP.
