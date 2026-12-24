"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowUpRight,
  CalendarDays,
  FolderKanban,
  LayoutGrid,
  List,
  PencilLine,
  Plus,
  Search,
  Trash2,
  UserRound,
  UsersRound,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import {
  api,
  dateLabel,
  fetchAllPages,
  message,
  priorities,
  projectStatuses,
  roles,
  statuses,
  taskStatusLabel,
  taskTransitions,
  type Activity,
  type Comment,
  type Page,
  type Project,
  type Task,
  type User,
} from "@/lib/api";
import {
  Avatar,
  Badge,
  Empty,
  ErrorBox,
  Heading,
  Loading,
  Pagination,
  Success,
  useResource,
} from "./ui";
import { TaskStatusControl, TaskTable } from "./dashboard";
import { ProjectForm, TaskForm, UserForm } from "./forms";

function SearchInput({
  value,
  onChange,
  placeholder,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
}) {
  return (
    <div className="search-field">
      <Search size={18} />
      <input
        aria-label={placeholder}
        placeholder={placeholder}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </div>
  );
}
function SelectFilter({
  value,
  onChange,
  options,
  label,
}: {
  value: string;
  onChange: (value: string) => void;
  options: string[];
  label: string;
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
    >
      <option value="">{label}</option>
      {options.map((option) => (
        <option key={option}>{option}</option>
      ))}
    </select>
  );
}

export function UsersView() {
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [active, setActive] = useState("");
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [editing, setEditing] = useState<User | "new" | null>(null);
  const [notice, setNotice] = useState("");
  const query = new URLSearchParams({
    search,
    page: String(page),
    page_size: "10",
  });
  if (role) query.set("role", role);
  if (active) query.set("active", active);
  const { data, loading, error } = useResource<Page<User>>(
    `/users?${query}`,
    refresh,
  );
  return (
    <>
      <Heading
        title="Team members"
        subtitle="Manage accounts, roles and workspace access."
        action={
          <button className="primary" onClick={() => setEditing("new")}>
            <Plus size={19} /> Add member
          </button>
        }
      />
      <Success text={notice} />
      <section className="panel">
        <div className="filters">
          <SearchInput
            value={search}
            onChange={(value) => {
              setSearch(value);
              setPage(1);
            }}
            placeholder="Search members…"
          />
          <select
            aria-label="Role"
            value={role}
            onChange={(event) => {
              setRole(event.target.value);
              setPage(1);
            }}
          >
            <option value="">All roles</option>
            {Object.entries(roles).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
          <select
            aria-label="Account status"
            value={active}
            onChange={(event) => {
              setActive(event.target.value);
              setPage(1);
            }}
          >
            <option value="">All account statuses</option>
            <option value="true">Active</option>
            <option value="false">Inactive</option>
          </select>
        </div>
        <ErrorBox error={error} />
        {loading ? (
          <Loading />
        ) : data?.items.length ? (
          <>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Role</th>
                    <th>Status</th>
                    <th>Joined</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((user) => (
                    <tr key={user.id}>
                      <td>
                        <div className="person">
                          <Avatar name={user.name} />
                          <div>
                            <strong>{user.name}</strong>
                            <span className="cell-subtitle">{user.email}</span>
                          </div>
                        </div>
                      </td>
                      <td>{roles[user.role]}</td>
                      <td>
                        <Badge text={user.active ? "Active" : "Inactive"} />
                      </td>
                      <td>{dateLabel(user.created_at)}</td>
                      <td>
                        <button
                          className="text-action"
                          onClick={() => setEditing(user)}
                        >
                          Edit <ArrowUpRight size={15} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={page}
              total={data.total}
              size={10}
              onChange={setPage}
            />
          </>
        ) : (
          !error && (
            <Empty
              title="No members found"
              description="Try a different search or add a new team member."
            />
          )
        )}
      </section>
      {editing && (
        <UserForm
          user={editing === "new" ? undefined : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            setRefresh((value) => value + 1);
            setNotice("Team member saved successfully.");
          }}
        />
      )}
    </>
  );
}

export function ProjectsView({ user }: { user: User }) {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [editing, setEditing] = useState(false);
  const [notice, setNotice] = useState("");
  const query = new URLSearchParams({
    search,
    page: String(page),
    page_size: "9",
  });
  if (status) query.set("status", status);
  const { data, loading, error } = useResource<Page<Project>>(
    `/projects?${query}`,
    refresh,
  );
  return (
    <>
      <Heading
        title="Projects"
        subtitle="Organize initiatives, track progress and bring your team together."
        action={
          user.role === "admin" && (
            <button className="primary" onClick={() => setEditing(true)}>
              <Plus size={19} /> New project
            </button>
          )
        }
      />
      <Success text={notice} />
      <div className="filters project-filters">
        <SearchInput
          value={search}
          onChange={(value) => {
            setSearch(value);
            setPage(1);
          }}
          placeholder="Search projects…"
        />
        <SelectFilter
          value={status}
          onChange={(value) => {
            setStatus(value);
            setPage(1);
          }}
          label="All statuses"
          options={projectStatuses}
        />
      </div>
      <ErrorBox error={error} />
      {loading ? (
        <Loading />
      ) : data?.items.length ? (
        <>
          <div className="project-grid">
            {data.items.map((project) => {
              const percent = project.total_tasks
                ? Math.round(
                    (project.completed_tasks / project.total_tasks) * 100,
                  )
                : 0;
              return (
                <Link
                  className="project-card"
                  href={`/workspace/projects/${project.id}`}
                  key={project.id}
                >
                  <div className="project-card-top">
                    <span className="stat-icon purple">
                      <FolderKanban size={23} />
                    </span>
                    <Badge text={project.status} />
                  </div>
                  <h2>{project.name}</h2>
                  <p className="project-description">
                    {project.description || "No description yet."}
                  </p>
                  <div className="progress-label">
                    <span>Progress</span>
                    <strong>{percent}%</strong>
                  </div>
                  <div className="progress">
                    <span style={{ width: `${percent}%` }} />
                  </div>
                  <div className="project-meta">
                    <span>
                      <CalendarDays size={16} /> {dateLabel(project.end_date)}
                    </span>
                    <span>
                      <UsersRound size={16} /> {project.developers.length}
                    </span>
                  </div>
                  <div className="project-card-bottom">
                    <div className="person">
                      <Avatar name={project.manager_name} />
                      <span>{project.manager_name}</span>
                    </div>
                    <ArrowUpRight size={18} />
                  </div>
                </Link>
              );
            })}
          </div>
          <Pagination
            page={page}
            total={data.total}
            size={9}
            onChange={setPage}
          />
        </>
      ) : (
        !error && (
          <Empty
            title="No projects found"
            description={
              user.role === "admin"
                ? "Create a project to start organizing your team's work."
                : "Your assigned projects will appear here."
            }
          />
        )
      )}
      {editing && (
        <ProjectForm
          onClose={() => setEditing(false)}
          onSaved={() => {
            setEditing(false);
            setRefresh((value) => value + 1);
            setNotice("Project created successfully.");
          }}
        />
      )}
    </>
  );
}

export function ProjectDetail({ user, id }: { user: User; id: string }) {
  const router = useRouter();
  const [refresh, setRefresh] = useState(0);
  const [editing, setEditing] = useState(false);
  const [newTask, setNewTask] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const {
    data: project,
    loading,
    error: loadError,
  } = useResource<Project>(`/projects/${id}`, refresh);
  const [page, setPage] = useState(1);
  const tasks = useResource<Page<Task>>(
    `/tasks?project_id=${id}&page=${page}&page_size=10`,
    refresh,
  );
  async function remove() {
    if (!window.confirm("Delete this project and all its tasks?")) return;
    try {
      await api(`/projects/${id}`, "DELETE");
      router.push("/workspace/projects");
    } catch (err) {
      setError(message(err));
    }
  }
  if (loading) return <Loading />;
  if (!project) return <ErrorBox error={loadError} />;
  const percent = project.total_tasks
    ? Math.round((project.completed_tasks / project.total_tasks) * 100)
    : 0;
  return (
    <>
      <Link className="back-link" href="/workspace/projects">
        <ArrowLeft size={17} /> All projects
      </Link>
      <Heading
        title={project.name}
        subtitle={project.description || "Project details and team progress"}
        action={
          user.role === "admin" && (
            <div className="button-group">
              <button className="secondary" onClick={() => setEditing(true)}>
                Edit project
              </button>
              <button
                aria-label="Delete project"
                className="danger-button"
                onClick={remove}
              >
                <Trash2 size={18} />
              </button>
            </div>
          )
        }
      />
      <ErrorBox error={error} />
      <Success text={notice} />
      <div className="detail-grid">
        <section className="panel detail-panel">
          <h2>Project overview</h2>
          <div className="detail-properties">
            <div>
              <span>Status</span>
              <Badge text={project.status} />
            </div>
            <div>
              <span>Start date</span>
              <strong>{dateLabel(project.start_date)}</strong>
            </div>
            <div>
              <span>End date</span>
              <strong>{dateLabel(project.end_date)}</strong>
            </div>
            <div>
              <span>Project manager</span>
              <div className="person">
                <Avatar name={project.manager_name} />
                {project.manager_name}
              </div>
            </div>
          </div>
          <div className="progress-label">
            <span>Task completion</span>
            <strong>{percent}%</strong>
          </div>
          <div className="progress">
            <span style={{ width: `${percent}%` }} />
          </div>
          <p className="muted">
            {project.completed_tasks} of {project.total_tasks} tasks completed
          </p>
        </section>
        <section className="panel detail-panel">
          <h2>Project team</h2>
          {project.developers.length ? (
            <div className="member-list">
              {project.developers.map((member) => (
                <div className="person" key={member.id}>
                  <Avatar name={member.name} />
                  <div>
                    <strong>{member.name}</strong>
                    <span className="cell-subtitle">Developer</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">No developers assigned yet.</p>
          )}
        </section>
      </div>
      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Project tasks</h2>
            <p>Track work and milestones</p>
          </div>
          {user.role === "manager" && (
            <button className="primary" onClick={() => setNewTask(true)}>
              <Plus size={18} /> New task
            </button>
          )}
        </div>
        <ErrorBox error={tasks.error} />
        {tasks.loading ? (
          <Loading />
        ) : (
          tasks.data && (
            <>
              <TaskTable tasks={tasks.data.items} />
              <Pagination
                page={page}
                total={tasks.data.total}
                size={10}
                onChange={setPage}
              />
            </>
          )
        )}
      </section>
      {editing && (
        <ProjectForm
          project={project}
          onClose={() => setEditing(false)}
          onSaved={() => {
            setEditing(false);
            setNotice("Project updated successfully.");
            setRefresh((value) => value + 1);
          }}
        />
      )}
      {newTask && (
        <TaskForm
          initialProject={project.id}
          onClose={() => setNewTask(false)}
          onSaved={() => {
            setNewTask(false);
            setRefresh((value) => value + 1);
          }}
        />
      )}
    </>
  );
}

function TaskBoard({
  tasks,
  user,
  busy,
  onStatusChange,
  onEdit,
}: {
  tasks: Task[];
  user: User;
  busy: boolean;
  onStatusChange: (task: Task, status: string) => void;
  onEdit?: (task: Task) => void;
}) {
  return (
    <div className="task-board">
      {statuses.map((status) => {
        const items = tasks.filter((task) => task.status === status);
        return (
          <section
            className="board-column"
            key={status}
            aria-label={`${status} tasks`}
          >
            <div className="board-column-header">
              <Badge text={status} />
              <span>{items.length}</span>
            </div>
            <div className="board-items">
              {items.map((task) => (
                <article className="board-card" key={task.id}>
                  <div className="board-card-meta">
                    <span>TF-{String(task.id).padStart(3, "0")}</span>
                    <Badge text={task.priority} />
                  </div>
                  <Link
                    className="board-card-title"
                    href={`/workspace/tasks/${task.id}`}
                  >
                    {task.title}
                  </Link>
                  <span className="muted board-project">
                    {task.project_name}
                  </span>
                  <div className="board-card-due">
                    <CalendarDays size={14} />
                    <span className={task.overdue ? "overdue-text" : ""}>
                      {dateLabel(task.due_date)}
                      {task.overdue ? " · Overdue" : ""}
                    </span>
                  </div>
                  <div className="board-card-footer">
                    <div className="person">
                      <Avatar name={task.assignee_name} />
                      <span>{task.assignee_name}</span>
                    </div>
                    {onEdit && (
                      <button
                        className="icon-button"
                        aria-label={`Edit ${task.title}`}
                        onClick={() => onEdit(task)}
                      >
                        <PencilLine size={15} />
                      </button>
                    )}
                  </div>
                  {taskTransitions(user.role, task.status).length > 0 && (
                    <TaskStatusControl
                      task={task}
                      user={user}
                      busy={busy}
                      onChange={onStatusChange}
                    />
                  )}
                </article>
              ))}
              {!items.length && <p className="board-empty">No tasks</p>}
            </div>
          </section>
        );
      })}
    </div>
  );
}

export function TasksView({ user }: { user: User }) {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [sort, setSort] = useState("due_asc");
  const [overdue, setOverdue] = useState(false);
  const [project, setProject] = useState("");
  const [assignee, setAssignee] = useState("");
  const [view, setView] = useState<"list" | "board">("list");
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<Task | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");
  const [notice, setNotice] = useState("");
  const projects = useResource<Page<Project>>(
    "/projects",
    0,
    fetchAllPages<Project>,
  );
  const developers = Array.from(
    new Map(
      projects.data?.items.flatMap((item) =>
        item.developers.map((developer) => [developer.id, developer] as const),
      ),
    ).values(),
  ).sort((first, second) => first.name.localeCompare(second.name) || first.id - second.id);
  const query = new URLSearchParams({
    search,
    sort,
    overdue: String(overdue),
  });
  if (status) query.set("status", status);
  if (priority) query.set("priority", priority);
  if (project) query.set("project_id", project);
  if (assignee) query.set("assignee_id", assignee);
  if (view === "list") {
    query.set("page", String(page));
    query.set("page_size", "10");
  }
  const { data, error, loading } = useResource<Page<Task>>(
    `/tasks?${query}`,
    refresh,
    view === "board" ? fetchAllPages<Task> : undefined,
  );
  async function changeStatus(task: Task, nextStatus: string) {
    setBusy(true);
    setActionError("");
    setNotice("");
    try {
      await api(`/tasks/${task.id}/status`, "PATCH", { status: nextStatus });
      setNotice(
        `TF-${String(task.id).padStart(3, "0")} moved to ${nextStatus}.`,
      );
      if (
        (status && status !== nextStatus) ||
        (overdue && nextStatus === "Completed")
      )
        setPage(1);
      setRefresh((value) => value + 1);
    } catch (err) {
      setActionError(message(err));
    } finally {
      setBusy(false);
    }
  }
  function clearFilters() {
    setSearch("");
    setStatus("");
    setPriority("");
    setProject("");
    setAssignee("");
    setOverdue(false);
    setSort("due_asc");
    setPage(1);
  }
  const hasFilters = Boolean(
    search || project || assignee || status || priority || overdue || sort !== "due_asc",
  );
  return (
    <>
      <Heading
        title={user.role === "developer" ? "My tasks" : "Tasks"}
        subtitle="Manage assignments, deadlines and task reviews in one place."
        action={
          user.role === "manager" && (
            <button className="primary" onClick={() => setCreating(true)}>
              <Plus size={19} /> New task
            </button>
          )
        }
      />
      <Success text={notice} />
      <ErrorBox error={actionError} />
      <section className="panel">
        <div className="task-view-toolbar">
          <div className="view-switcher" role="group" aria-label="Task view">
            <button
              className={view === "list" ? "selected" : ""}
              aria-pressed={view === "list"}
              onClick={() => {
                setView("list");
                setPage(1);
              }}
            >
              <List size={17} /> List
            </button>
            <button
              className={view === "board" ? "selected" : ""}
              aria-pressed={view === "board"}
              onClick={() => {
                setView("board");
                setPage(1);
              }}
            >
              <LayoutGrid size={17} /> Board
            </button>
          </div>
          {data && (
            <span className="muted">
              {data.total} {data.total === 1 ? "task" : "tasks"}
            </span>
          )}
        </div>
        <div className="filters">
          <SearchInput
            value={search}
            onChange={(value) => {
              setSearch(value);
              setPage(1);
            }}
            placeholder="Search tasks…"
          />
          <select
            aria-label="Project filter"
            value={project}
            onChange={(event) => {
              setProject(event.target.value);
              setPage(1);
            }}
            disabled={projects.loading}
          >
            <option value="">All projects</option>
            {projects.data?.items.map((item) => (
              <option value={item.id} key={item.id}>
                {item.name}
              </option>
            ))}
          </select>
          {user.role !== "developer" && (
            <select
              aria-label="Filter by developer"
              value={assignee}
              onChange={(event) => {
                setAssignee(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All developers</option>
              {developers.map((developer) => (
                <option key={developer.id} value={developer.id}>
                  {developer.name}
                </option>
              ))}
            </select>
          )}
          <SelectFilter
            label="All statuses"
            options={statuses}
            value={status}
            onChange={(value) => {
              setStatus(value);
              setPage(1);
            }}
          />
          <SelectFilter
            label="All priorities"
            options={priorities}
            value={priority}
            onChange={(value) => {
              setPriority(value);
              setPage(1);
            }}
          />
          <select
            aria-label="Sort by"
            value={sort}
            onChange={(event) => {
              setSort(event.target.value);
              setPage(1);
            }}
          >
            <option value="due_asc">Due date ↑</option>
            <option value="due_desc">Due date ↓</option>
            <option value="recent">Recently updated</option>
          </select>
          <label className="filter-check">
            <input
              type="checkbox"
              checked={overdue}
              onChange={(event) => {
                setOverdue(event.target.checked);
                setPage(1);
              }}
            />{" "}
            Overdue
          </label>
          {hasFilters && (
            <button className="text-action clear-filter" onClick={clearFilters}>
              Clear filters
            </button>
          )}
        </div>
        <ErrorBox error={projects.error} />
        <ErrorBox error={error} />
        {loading ? (
          <Loading />
        ) : (
          data &&
          (view === "board" ? (
            <TaskBoard
              tasks={data.items}
              user={user}
              busy={busy}
              onStatusChange={changeStatus}
              onEdit={user.role === "manager" ? setEditing : undefined}
            />
          ) : (
            <>
              <TaskTable
                tasks={data.items}
                user={user}
                busy={busy}
                onStatusChange={changeStatus}
                onEdit={user.role === "manager" ? setEditing : undefined}
              />
              <Pagination
                page={page}
                total={data.total}
                size={10}
                onChange={setPage}
              />
            </>
          ))
        )}
      </section>
      {(creating || editing) && (
        <TaskForm
          task={editing || undefined}
          initialProject={project ? Number(project) : undefined}
          onClose={() => {
            setCreating(false);
            setEditing(null);
          }}
          onSaved={() => {
            setCreating(false);
            setEditing(null);
            setPage(1);
            setRefresh((value) => value + 1);
            setNotice(editing ? "Task updated." : "Task created and assigned.");
          }}
        />
      )}
    </>
  );
}

export function TaskDetail({ id, user }: { id: string; user: User }) {
  const router = useRouter();
  const [refresh, setRefresh] = useState(0);
  const [editing, setEditing] = useState(false);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const {
    data: task,
    loading,
    error: loadError,
  } = useResource<Task>(`/tasks/${id}`, refresh);
  const [commentPage, setCommentPage] = useState(1);
  const [activityPage, setActivityPage] = useState(1);
  const [activityTab, setActivityTab] = useState<"comments" | "history">(
    "comments",
  );
  const comments = useResource<Page<Comment>>(
    `/tasks/${id}/comments?page=${commentPage}&page_size=10`,
    refresh,
  );
  const activity = useResource<Page<Activity>>(
    `/tasks/${id}/activity?page=${activityPage}&page_size=10`,
    refresh,
  );
  async function changeStatus(status: string) {
    setBusy(true);
    setError("");
    try {
      await api(`/tasks/${id}/status`, "PATCH", { status });
      setNotice("Task status updated.");
      setRefresh((value) => value + 1);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  async function addComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(`/tasks/${id}/comments`, "POST", { body: comment });
      setComment("");
      setCommentPage(1);
      setRefresh((value) => value + 1);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  async function remove() {
    if (!window.confirm("Delete this task and its history?")) return;
    try {
      await api(`/tasks/${id}`, "DELETE");
      router.push("/workspace/tasks");
    } catch (err) {
      setError(message(err));
    }
  }
  if (loading) return <Loading />;
  if (!task) return <ErrorBox error={loadError} />;
  const available = taskTransitions(user.role, task.status);
  return (
    <>
      <Link href="/workspace/tasks" className="back-link">
        <ArrowLeft size={17} /> All tasks
      </Link>
      <Heading
        title={task.title}
        subtitle={`TF-${String(task.id).padStart(3, "0")} · ${task.project_name}`}
        action={
          user.role === "manager" && (
            <div className="button-group">
              <button className="secondary" onClick={() => setEditing(true)}>
                Edit task
              </button>
              <button
                className="danger-button"
                aria-label="Delete task"
                onClick={remove}
              >
                <Trash2 size={18} />
              </button>
            </div>
          )
        }
      />
      <ErrorBox error={error} />
      <Success text={notice} />
      <div className="task-detail-layout">
        <div className="detail-main">
          <section className="panel detail-panel">
            <h2>Description</h2>
            <p className="description-text">
              {task.description || "No description provided."}
            </p>
            <div className="button-group wrap">
              {available.map((status) => (
                <button
                  key={status}
                  className={
                    status === "Pending" ||
                    (user.role === "manager" && status === "In Progress")
                      ? "secondary"
                      : "primary"
                  }
                  disabled={busy}
                  onClick={() => changeStatus(status)}
                >
                  {taskStatusLabel(user.role, status)}
                </button>
              ))}
            </div>
          </section>
          <section className="panel detail-panel activity-panel">
            <div className="activity-heading">
              <h2>Activity</h2>
              <div
                className="view-switcher"
                role="group"
                aria-label="Task activity view"
              >
                <button
                  className={activityTab === "comments" ? "selected" : ""}
                  aria-pressed={activityTab === "comments"}
                  onClick={() => setActivityTab("comments")}
                >
                  Comments {comments.data ? `(${comments.data.total})` : ""}
                </button>
                <button
                  className={activityTab === "history" ? "selected" : ""}
                  aria-pressed={activityTab === "history"}
                  onClick={() => setActivityTab("history")}
                >
                  History {activity.data ? `(${activity.data.total})` : ""}
                </button>
              </div>
            </div>
            {activityTab === "comments" ? (
              <>
                <ErrorBox error={comments.error} />
                {comments.loading ? (
                  <Loading />
                ) : comments.data?.items.length ? (
                  <div className="comment-list">
                    {comments.data.items.map((item) => (
                      <article key={item.id} className="comment">
                        <Avatar name={item.author_name} />
                        <div>
                          <strong>{item.author_name}</strong>
                          <span className="comment-date">
                            {new Date(item.created_at).toLocaleString()}
                          </span>
                          <p>{item.body}</p>
                        </div>
                      </article>
                    ))}
                    {comments.data.total > 10 && (
                      <Pagination
                        page={commentPage}
                        total={comments.data.total}
                        size={10}
                        onChange={setCommentPage}
                      />
                    )}
                  </div>
                ) : (
                  <p className="empty-inline">
                    No comments yet. Start a conversation.
                  </p>
                )}
                {user.role !== "admin" && (
                  <form className="form-stack" onSubmit={addComment}>
                    <label>
                      Write a comment
                      <textarea
                        value={comment}
                        onChange={(event) => setComment(event.target.value)}
                        required
                        maxLength={3000}
                        rows={3}
                        placeholder="Share a progress update…"
                      />
                    </label>
                    <div className="align-right">
                      <button
                        className="primary"
                        disabled={busy || !comment.trim()}
                      >
                        Post comment
                      </button>
                    </div>
                  </form>
                )}
              </>
            ) : (
              <>
                <ErrorBox error={activity.error} />
                {activity.loading ? (
                  <Loading />
                ) : activity.data?.items.length ? (
                  <div className="timeline">
                    {activity.data.items.map((item) => (
                      <div className="timeline-item" key={item.id}>
                        <span className="timeline-dot" />
                        <div>
                          <strong>{item.actor_name}</strong>
                          <p>{item.detail}</p>
                          <small>
                            {new Date(item.created_at).toLocaleString()}
                          </small>
                        </div>
                      </div>
                    ))}
                    {activity.data.total > 10 && (
                      <Pagination
                        page={activityPage}
                        total={activity.data.total}
                        size={10}
                        onChange={setActivityPage}
                      />
                    )}
                  </div>
                ) : (
                  <p className="empty-inline">No activity recorded yet.</p>
                )}
              </>
            )}
          </section>
        </div>
        <aside className="detail-side">
          <section className="panel detail-panel">
            <h2>Task details</h2>
            <div className="detail-properties vertical">
              <div>
                <span>Status</span>
                <Badge text={task.status} />
              </div>
              <div>
                <span>Priority</span>
                <Badge text={task.priority} />
              </div>
              <div>
                <span>Assignee</span>
                <div className="person">
                  <Avatar name={task.assignee_name} />
                  {task.assignee_name}
                </div>
              </div>
              <div>
                <span>Project</span>
                <Link
                  className="text-action"
                  href={`/workspace/projects/${task.project_id}`}
                >
                  {task.project_name}
                </Link>
              </div>
              <div>
                <span>Start date</span>
                <strong>{dateLabel(task.start_date)}</strong>
              </div>
              <div>
                <span>Due date</span>
                <strong className={task.overdue ? "overdue-text" : ""}>
                  {dateLabel(task.due_date)}
                  {task.overdue ? " · Overdue" : ""}
                </strong>
              </div>
              <div>
                <span>Created</span>
                <strong>{dateLabel(task.created_at)}</strong>
              </div>
              <div>
                <span>Updated</span>
                <strong>{dateLabel(task.updated_at)}</strong>
              </div>
            </div>
          </section>
        </aside>
      </div>
      {editing && (
        <TaskForm
          task={task}
          onClose={() => setEditing(false)}
          onSaved={() => {
            setEditing(false);
            setRefresh((value) => value + 1);
          }}
        />
      )}
    </>
  );
}

export function ProfileView({
  user,
  onUpdated,
}: {
  user: User;
  onUpdated: (user: User) => void;
}) {
  const [name, setName] = useState(user.name);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const updated = await api<User>("/auth/me", "PATCH", { name });
      onUpdated(updated);
      setNotice("Profile updated successfully.");
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Heading
        title="My profile"
        subtitle="Manage your personal information and account."
      />
      <section className="panel profile-panel">
        <div className="profile-header">
          <Avatar name={user.name} size="large" />
          <div>
            <h2>{user.name}</h2>
            <p>{roles[user.role]}</p>
          </div>
        </div>
        <form className="form-stack" onSubmit={submit}>
          <ErrorBox error={error} />
          <Success text={notice} />
          <label>
            Full name
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              required
              minLength={2}
              maxLength={100}
            />
          </label>
          <label>
            Email address
            <input value={user.email} disabled />
          </label>
          <label>
            Role
            <input value={roles[user.role]} disabled />
          </label>
          <div className="profile-info">
            <UserRound size={17} /> Member since {dateLabel(user.created_at)}
          </div>
          <div className="align-right">
            <button className="primary" disabled={busy}>
              Save changes
            </button>
          </div>
        </form>
      </section>
    </>
  );
}
