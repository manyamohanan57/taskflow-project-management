"use client";

import Link from "next/link";
import {
  ArrowUpRight,
  CalendarDays,
  CheckCircle2,
  CircleAlert,
  ClipboardList,
  FolderKanban,
  ListTodo,
  PencilLine,
  Timer,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  type Dashboard,
  type Task,
  type User,
  dateLabel,
  roles,
  taskStatusLabel,
  taskTransitions,
} from "@/lib/api";
import {
  Avatar,
  Badge,
  Empty,
  ErrorBox,
  Heading,
  Loading,
  useResource,
} from "./ui";

export function TaskStatusControl({
  task,
  user,
  busy,
  onChange,
}: {
  task: Task;
  user?: User;
  busy?: boolean;
  onChange?: (task: Task, status: string) => void;
}) {
  const transitions = user ? taskTransitions(user.role, task.status) : [];
  if (!onChange || !user || !transitions.length)
    return <Badge text={task.status} />;
  return (
    <select
      className={`task-status-select ${task.status.toLowerCase().replaceAll(" ", "-")}`}
      value={task.status}
      aria-label={`Status of ${task.title}`}
      disabled={busy}
      onChange={(event) => onChange(task, event.target.value)}
    >
      <option value={task.status}>{task.status}</option>
      {transitions.map((status) => (
        <option key={status} value={status}>
          {taskStatusLabel(user.role, status)}
        </option>
      ))}
    </select>
  );
}

export function TaskTable({
  tasks,
  user,
  busy,
  onStatusChange,
  onEdit,
}: {
  tasks: Task[];
  user?: User;
  busy?: boolean;
  onStatusChange?: (task: Task, status: string) => void;
  onEdit?: (task: Task) => void;
}) {
  if (!tasks.length)
    return (
      <Empty
        title="No tasks found"
        description="Tasks will appear here when they are created or assigned."
      />
    );
  return (
    <div className="table-scroll task-table">
      <table>
        <thead>
          <tr>
            <th>Work item</th>
            <th>Assignee</th>
            <th>Priority</th>
            <th>Status</th>
            <th>Due date</th>
            <th>Updated</th>
            <th>
              <span className="sr-only">Details</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {tasks.map((task) => (
            <tr key={task.id}>
              <td>
                <Link
                  className="table-title"
                  href={`/workspace/tasks/${task.id}`}
                >
                  {task.title}
                </Link>
                <span className="cell-subtitle">
                  {task.project_name} · TF-{String(task.id).padStart(3, "0")}
                </span>
              </td>
              <td data-label="Assignee">
                <div className="person">
                  <Avatar name={task.assignee_name} />
                  <span>{task.assignee_name}</span>
                </div>
              </td>
              <td data-label="Priority">
                <Badge text={task.priority} />
              </td>
              <td data-label="Status">
                <TaskStatusControl
                  task={task}
                  user={user}
                  busy={busy}
                  onChange={onStatusChange}
                />
              </td>
              <td
                data-label="Due date"
                className={task.overdue ? "overdue-text" : ""}
              >
                {dateLabel(task.due_date)}
                {task.overdue && (
                  <small className="cell-subtitle overdue-text">Overdue</small>
                )}
              </td>
              <td data-label="Updated">{dateLabel(task.updated_at)}</td>
              <td>
                <div className="row-actions">
                  {onEdit && (
                    <button
                      className="icon-button"
                      title="Edit task"
                      aria-label={`Edit ${task.title}`}
                      onClick={() => onEdit(task)}
                    >
                      <PencilLine size={16} />
                    </button>
                  )}
                  <Link
                    className="icon-button"
                    aria-label={`Open ${task.title}`}
                    href={`/workspace/tasks/${task.id}`}
                  >
                    <ArrowUpRight size={18} />
                  </Link>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function DashboardView({ user }: { user: User }) {
  const { data, error, loading } = useResource<Dashboard>("/dashboard");
  const date = new Date().toLocaleDateString("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
  });
  const subtitle =
    user.role === "admin"
      ? "Here’s what’s happening across your workspace."
      : user.role === "manager"
        ? "Track your projects and keep your team moving."
        : "Here’s an overview of your assigned work and progress.";
  if (loading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  const breakdown = [
    { name: "Completed", value: data.completed, color: "#18a583" },
    { name: "In progress", value: data.in_progress, color: "#6256df" },
    { name: "In review", value: data.in_review, color: "#e8a33d" },
    { name: "Pending", value: data.pending, color: "#cbd3e2" },
  ];
  let start = 0;
  const segments = breakdown
    .map((item) => {
      const end =
        start + (data.total_tasks ? (item.value / data.total_tasks) * 100 : 0);
      const segment = `${item.color} ${start}% ${end}%`;
      start = end;
      return segment;
    })
    .join(", ");
  const cards = [
    {
      label: "Total projects",
      value: data.total_projects,
      Icon: FolderKanban,
      color: "purple",
      caption: "Projects in your scope",
    },
    {
      label: "Total tasks",
      value: data.total_tasks,
      Icon: ClipboardList,
      color: "blue",
      caption: `${data.pending} pending · ${data.in_progress} in progress`,
    },
    {
      label: "In progress",
      value: data.in_progress,
      Icon: Timer,
      color: "blue",
      caption: `${data.in_review} awaiting review`,
    },
    {
      label: "Completed",
      value: data.completed,
      Icon: CheckCircle2,
      color: "green",
      caption: `${data.completion_percentage}% completion rate`,
    },
    {
      label: "Overdue tasks",
      value: data.overdue,
      Icon: CircleAlert,
      color: "orange",
      caption: "Tasks past their due date",
    },
  ];
  if (data.user_counts) {
    cards.push(
      {
        label: "Total users",
        value: data.user_counts.total,
        Icon: Users,
        color: "purple",
        caption: `${data.user_counts.admin} administrator${data.user_counts.admin === 1 ? "" : "s"}`,
      },
      {
        label: "Project managers",
        value: data.user_counts.manager,
        Icon: Users,
        color: "blue",
        caption: "Registered manager accounts",
      },
      {
        label: "Developers",
        value: data.user_counts.developer,
        Icon: Users,
        color: "green",
        caption: "Registered developer accounts",
      },
    );
  }
  return (
    <>
      <Heading
        title={`Good to see you, ${user.name.split(" ")[0]}`}
        subtitle={subtitle}
        action={
          <span className="date-chip">
            <CalendarDays size={16} />
            {date}
          </span>
        }
      />
      <div className="stats-grid">
        {cards.map(({ label, value, Icon, color, caption }) => (
          <article className="stat-card" key={label}>
            <div className="stat-top">
              <span className={`stat-icon ${color}`}>
                <Icon size={21} />
              </span>
              <span>{label}</span>
            </div>
            <strong>{value}</strong>
            <p>{caption}</p>
          </article>
        ))}
      </div>
      <section className="panel recent">
        <div className="panel-heading">
          <div>
            <h2>{user.role === "developer" ? "My work" : "Recent tasks"}</h2>
            <p>Latest updates across assigned projects</p>
          </div>
          <Link className="text-action" href="/workspace/tasks">
            View all tasks <ArrowUpRight size={17} />
          </Link>
        </div>
        <TaskTable tasks={data.recent_tasks} />
      </section>
      <div className="chart-grid">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Task overview</h2>
              <p>Distribution of tasks by status</p>
            </div>
            <span className="chart-icon">
              <ListTodo size={20} />
            </span>
          </div>
          <div className="donut-layout">
            <div
              className="donut"
              role="img"
              aria-label={`${data.total_tasks} tasks, ${data.completion_percentage}% completed`}
              style={{
                background: data.total_tasks
                  ? `conic-gradient(${segments})`
                  : "#e7eaf2",
              }}
            >
              <div>
                <strong>{data.total_tasks}</strong>
                <span>Total tasks</span>
              </div>
            </div>
            <div className="legend">
              {breakdown.map((item) => (
                <div key={item.name}>
                  <span
                    className="legend-dot"
                    style={{ background: item.color }}
                  />
                  <span>{item.name}</span>
                  <strong>{item.value}</strong>
                </div>
              ))}
            </div>
          </div>
        </section>
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Priority distribution</h2>
              <p>Workload across priority levels</p>
            </div>
            <span className="chart-icon">
              <TrendingUp size={20} />
            </span>
          </div>
          <div
            className="bar-chart"
            role="img"
            aria-label={Object.entries(data.priorities)
              .map(([key, value]) => `${key}: ${value}`)
              .join(", ")}
          >
            {Object.entries(data.priorities).map(([key, value]) => (
              <div className="bar-column" key={key}>
                <strong>{value}</strong>
                <div className="bar-track">
                  <div
                    className={`bar ${key.toLowerCase()}`}
                    style={{
                      height: `${data.total_tasks ? (value / Math.max(...Object.values(data.priorities), 1)) * 100 : 0}%`,
                    }}
                  />
                </div>
                <span>{key}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
      {user.role !== "developer" && (
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Team performance</h2>
              <p>Task completion by developer</p>
            </div>
          </div>
          {data.team.length ? (
            <div className="team-list">
              {data.team.map((member) => (
                <div key={member.id} className="team-row">
                  <div className="person">
                    <Avatar name={member.name} />
                    <strong>{member.name}</strong>
                  </div>
                  <div className="progress">
                    <span
                      style={{
                        width: `${member.completion_percentage}%`,
                      }}
                    />
                  </div>
                  <span>
                    {member.completed}/{member.total} completed ({member.completion_percentage}%)
                    <small className="team-status-breakdown">
                      {member.pending} pending · {member.in_progress} in progress ·{" "}
                      {member.in_review} in review · {member.overdue} overdue
                    </small>
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <Empty
              title="No team activity yet"
              description="Assign tasks to your team to see their progress."
            />
          )}
        </section>
      )}
      <div className="dashboard-foot">
        <Timer size={15} /> Live data from your workspace <span>·</span>{" "}
        {roles[user.role]}
      </div>
    </>
  );
}
