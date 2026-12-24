# TaskFlow MongoDB schema

The application uses a dedicated MongoDB database named `taskflow` by default. All records have integer MongoDB `_id` fields and the API continues to expose those values as `id`. References and existing URLs survive the PostgreSQL import. Passwords are Argon2 hashes, and login emails are stored lowercase.

| Collection | Document fields |
| --- | --- |
| `users` | `_id`, `name`, `email`, `password_hash`, `role`, `active`, `created_at`, optional `phone` |
| `projects` | `_id`, `name`, `description`, `manager_id`, `developer_ids`, `status`, `start_date`, `end_date`, `created_at` |
| `tasks` | `_id`, `project_id`, `assignee_id`, `title`, `description`, `priority`, `status`, `start_date`, `due_date`, `created_at`, `updated_at` |
| `comments` | `_id`, `task_id`, `author_id`, `body`, `created_at` |
| `activity_logs` | `_id`, `task_id`, `actor_id`, `action`, `detail`, `created_at` |
| `counters` | Per-collection numeric ID sequences and a transaction coordination record |
| `auth_sessions` | JWT session ID, user reference and expiration. Logout removes the session. |
| `sign_in_emails` | Recipient, sign-in timestamp, retry schedule, attempt count, lease and expiry. Successful delivery removes the queue record. |

Membership is embedded in its project as a bounded array of up to 100 distinct developer IDs. Tasks, comments, and activity entries are separate documents with indexed references. Calendar dates are ISO `YYYY-MM-DD` strings to preserve date-only semantics, and event timestamps use native UTC BSON dates.

The signup page combines first and last name into the existing display-name field and stores the phone number in international format. Phone numbers are kept out of the public user response schema.

## Validation and consistency

- MongoDB validators enforce required fields, BSON types, role/status/priority enums, unique membership IDs and date ordering. Pydantic verifies calendar dates, input lengths and request shapes.
- The API checks active manager and developer roles and project membership before accepting assignments. It scopes reads and writes to the authenticated user.
- Writes affecting cross-collection references, cascades and audit history use replica-set transactions with majority acknowledgment. A shared coordination document orders these writes so concurrent requests cannot invalidate a relationship after it has been checked. This is appropriate for the assessment workload and limits write throughput under heavy contention.
- Provision validation rules and indexes with a setup identity. The running API can use a separate Atlas database user with access limited to `taskflow`.

## Indexes

- The unique index on `users.email` enforces login email uniqueness. Role, name and ID support filtered user lists.
- Projects index manager and developer membership alongside creation time, and also index workspace-wide creation order.
- Tasks index project/status/due date and assignee/status/due date for scoped views. Due date and update time indexes support ordered task views.
- Comments and activity index task ID, timestamp and ID for paginated timelines.
- Literal, case-insensitive substring matching can scan records within the caller’s scope. Use Atlas Search for large text-search workloads.

The PostgreSQL DDL in `schema.sql` and the Alembic files describe the historical source for the one-time importer.

Authentication session and email queue records have TTL indexes on their expiration date. The mail worker uses an additional index on the next delivery time.
