# TaskFlow database design

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : manages
    USERS ||--o{ PROJECT_MEMBERS : joins
    PROJECTS ||--o{ PROJECT_MEMBERS : contains
    PROJECTS ||--o{ TASKS : contains
    USERS ||--o{ TASKS : assigned
    TASKS ||--o{ COMMENTS : receives
    USERS ||--o{ COMMENTS : authors
    TASKS ||--o{ ACTIVITY_LOGS : records
    USERS ||--o{ ACTIVITY_LOGS : performs
```

| Table | Columns |
|---|---|
| users | id, name, email, password_hash, role, active, created_at |
| projects | id, name, description, manager_id, start_date, end_date, status, created_at |
| project_members | project_id, user_id (composite primary key) |
| tasks | id, title, description, project_id, assignee_id, priority, status, start_date, due_date, created_at, updated_at |
| comments | id, task_id, author_id, body, created_at |
| activity_logs | id, task_id, actor_id, action, detail, created_at |

Project membership is many-to-many. Deleting a project cascades to its memberships and tasks, and deleting a task cascades to its comments and activity. User accounts can be deactivated, preserving authored history. Existing project assignments must be removed before changing a user's role or access.

## Indexes

| Index | Rationale |
| --- | --- |
| users.email (unique) | Fast authentication and unique accounts |
| users.role | Role-based admin filters |
| projects.manager_id, projects.status | Assigned project scope and status filter |
| projects.name | Project lookup and ordered lists |
| project_members(project_id, user_id) | Unique assignment and project membership lookup |
| project_members.user_id | Developer project scope |
| tasks(project_id, status) | Manager/project analytics and task status filters |
| tasks(assignee_id, status) | Developer-owned task queries and dashboard counts |
| tasks.project_id, tasks.assignee_id | Foreign-key lookups and joins |
| tasks.priority, tasks.due_date, tasks.title | Priority filtering, overdue queries and due-date sorting |
| comments.task_id, activity_logs.task_id | Task collaboration history retrieval |

The B-tree indexes on names and titles support equality and ordered scans. A contains-search (`ILIKE '%query%'`) uses a scan on small assessment datasets. Larger deployments can use PostgreSQL's trigram indexes if needed.

List queries select scoped data using joins, aggregate project statistics in a subquery, load memberships for an entire page in one query, and apply SQL pagination. Dashboard totals, status and priority counts are calculated in SQL rather than stored or hardcoded.
