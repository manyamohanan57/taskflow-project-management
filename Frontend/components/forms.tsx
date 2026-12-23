"use client";

import { useState, type FormEvent } from "react";
import {
  api,
  fetchAllPages,
  type Page,
  type Project,
  type Task,
  type User,
  message,
  priorities,
  projectStatuses,
  roles,
  today,
} from "@/lib/api";
import { ErrorBox, Loading, Modal, useResource } from "./ui";

function formValues(event: FormEvent<HTMLFormElement>) {
  event.preventDefault();
  return new FormData(event.currentTarget);
}

export function UserForm({
  user,
  onClose,
  onSaved,
}: {
  user?: User;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    const form = Object.fromEntries(formValues(event));
    setBusy(true);
    setError("");
    try {
      await api(
        user ? `/users/${user.id}` : "/users",
        user ? "PATCH" : "POST",
        user
          ? { name: form.name, role: form.role, active: form.active === "true" }
          : form,
      );
      onSaved();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal
      title={user ? "Edit team member" : "Add team member"}
      subtitle="Manage access to the TaskFlow workspace."
      onClose={onClose}
    >
      <form className="form-stack modal-body" onSubmit={submit}>
        <ErrorBox error={error} />
        <label>
          Full name
          <input
            name="name"
            required
            minLength={2}
            maxLength={100}
            defaultValue={user?.name}
            placeholder="Alex Morgan"
          />
        </label>
        {!user && (
          <>
            <label>
              Email address
              <input
                type="email"
                name="email"
                required
                placeholder="alex@example.com"
              />
            </label>
            <label>
              Password
              <input
                type="password"
                name="password"
                required
                minLength={8}
                maxLength={128}
                placeholder="At least 8 characters"
              />
            </label>
          </>
        )}
        <label>
          Role
          <select name="role" defaultValue={user?.role || "developer"}>
            {Object.entries(roles).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        {user && (
          <label>
            Account status
            <select name="active" defaultValue={String(user.active)}>
              <option value="true">Active</option>
              <option value="false">Inactive</option>
            </select>
          </label>
        )}
        <div className="modal-actions">
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : user ? "Save changes" : "Add member"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function ProjectForm({
  project,
  onClose,
  onSaved,
}: {
  project?: Project;
  onClose: () => void;
  onSaved: () => void;
}) {
  const {
    data,
    error: loadError,
    loading,
  } = useResource<Page<User>>("/users", 0, fetchAllPages<User>);
  const [selected, setSelected] = useState<number[]>(
    project?.developer_ids || [],
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    const form = Object.fromEntries(formValues(event));
    setBusy(true);
    setError("");
    try {
      await api(
        project ? `/projects/${project.id}` : "/projects",
        project ? "PUT" : "POST",
        {
          ...form,
          manager_id: Number(form.manager_id),
          developer_ids: selected,
        },
      );
      onSaved();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal
      title={project ? "Edit project" : "Create project"}
      subtitle="Set up your project and assign the right team."
      onClose={onClose}
    >
      {loading ? (
        <Loading />
      ) : (
        <form className="form-stack modal-body" onSubmit={submit}>
          <ErrorBox error={error || loadError} />
          <label>
            Project name
            <input
              name="name"
              required
              minLength={2}
              maxLength={150}
              defaultValue={project?.name}
              placeholder="Website redesign"
            />
          </label>
          <label>
            Description
            <textarea
              name="description"
              rows={3}
              maxLength={5000}
              defaultValue={project?.description}
              placeholder="What is this project about?"
            />
          </label>
          <div className="form-row">
            <label>
              Start date
              <input
                type="date"
                name="start_date"
                required
                defaultValue={project?.start_date || today()}
              />
            </label>
            <label>
              End date
              <input
                type="date"
                name="end_date"
                required
                defaultValue={project?.end_date}
              />
            </label>
          </div>
          <div className="form-row">
            <label>
              Project manager
              <select
                name="manager_id"
                required
                defaultValue={project?.manager_id || ""}
              >
                <option value="">Select manager</option>
                {data?.items
                  .filter((user) => user.role === "manager" && user.active)
                  .map((user) => (
                    <option key={user.id} value={user.id}>
                      {user.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Status
              <select
                name="status"
                defaultValue={project?.status || "Planning"}
              >
                {projectStatuses.map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
          </div>
          <label>
            Team members{" "}
            <span className="muted">({selected.length} selected)</span>
          </label>
          <div className="checkbox-list">
            {data?.items
              .filter((user) => user.role === "developer" && user.active)
              .map((user) => (
                <label key={user.id} className="checkbox-option">
                  <input
                    type="checkbox"
                    checked={selected.includes(user.id)}
                    onChange={(event) =>
                      setSelected((current) =>
                        event.target.checked
                          ? [...current, user.id]
                          : current.filter((id) => id !== user.id),
                      )
                    }
                  />
                  {user.name}
                </label>
              ))}
            {!data?.items.some(
              (user) => user.role === "developer" && user.active,
            ) && (
              <p className="muted">Add developers from Team members first.</p>
            )}
          </div>
          <div className="modal-actions">
            <button type="button" className="secondary" onClick={onClose}>
              Cancel
            </button>
            <button className="primary" disabled={busy || !!loadError}>
              {busy ? "Saving…" : project ? "Save changes" : "Create project"}
            </button>
          </div>
        </form>
      )}
    </Modal>
  );
}

export function TaskForm({
  task,
  initialProject,
  onClose,
  onSaved,
}: {
  task?: Task;
  initialProject?: number;
  onClose: () => void;
  onSaved: () => void;
}) {
  const {
    data,
    error: loadError,
    loading,
  } = useResource<Page<Project>>("/projects", 0, fetchAllPages<Project>);
  const [projectId, setProjectId] = useState(
    task?.project_id || initialProject || 0,
  );
  const [assignee, setAssignee] = useState(task?.assignee_id || 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const project = data?.items.find((item) => item.id === projectId);
  async function submit(event: FormEvent<HTMLFormElement>) {
    const form = Object.fromEntries(formValues(event));
    setBusy(true);
    setError("");
    try {
      await api(task ? `/tasks/${task.id}` : "/tasks", task ? "PUT" : "POST", {
        ...form,
        project_id: projectId,
        assignee_id: assignee,
      });
      onSaved();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal
      title={task ? "Edit task" : "Create task"}
      subtitle="Give your team a clear next step."
      onClose={onClose}
    >
      {loading ? (
        <Loading />
      ) : (
        <form className="form-stack modal-body" onSubmit={submit}>
          <ErrorBox error={error || loadError} />
          <label>
            Task title
            <input
              name="title"
              required
              minLength={2}
              maxLength={200}
              defaultValue={task?.title}
              placeholder="Implement login flow"
            />
          </label>
          <label>
            Description
            <textarea
              name="description"
              rows={3}
              maxLength={5000}
              defaultValue={task?.description}
              placeholder="Add task details and acceptance criteria"
            />
          </label>
          <label>
            Project
            <select
              required
              value={projectId || ""}
              onChange={(event) => {
                setProjectId(Number(event.target.value));
                setAssignee(0);
              }}
            >
              <option value="">Select project</option>
              {data?.items.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          <div className="form-row">
            <label>
              Assign to
              <select
                required
                value={assignee || ""}
                onChange={(event) => setAssignee(Number(event.target.value))}
              >
                <option value="">Select developer</option>
                {project?.developers
                  .filter((user) => user.active)
                  .map((user) => (
                    <option value={user.id} key={user.id}>
                      {user.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Priority
              <select name="priority" defaultValue={task?.priority || "Medium"}>
                {priorities.map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
          </div>
          <div className="form-row">
            <label>
              Start date
              <input
                name="start_date"
                type="date"
                required
                defaultValue={task?.start_date || today()}
              />
            </label>
            <label>
              Due date
              <input
                name="due_date"
                type="date"
                required
                defaultValue={task?.due_date}
              />
            </label>
          </div>
          <div className="modal-actions">
            <button type="button" className="secondary" onClick={onClose}>
              Cancel
            </button>
            <button className="primary" disabled={busy || !!loadError}>
              {busy ? "Saving…" : task ? "Save changes" : "Create task"}
            </button>
          </div>
        </form>
      )}
    </Modal>
  );
}
