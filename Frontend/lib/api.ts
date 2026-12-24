export type Role = "admin" | "manager" | "developer";
export type User = {
  id: number;
  name: string;
  email: string;
  role: Role;
  active: boolean;
  created_at: string;
};
export type Task = {
  id: number;
  title: string;
  description: string;
  project_id: number;
  project_name: string;
  assignee_id: number;
  assignee_name: string;
  status: string;
  priority: string;
  start_date: string;
  due_date: string;
  overdue: boolean;
  created_at: string;
  updated_at: string;
};
export type Project = {
  id: number;
  name: string;
  description: string;
  manager_id: number;
  manager_name: string;
  developer_ids: number[];
  developers: User[];
  start_date: string;
  end_date: string;
  status: string;
  total_tasks: number;
  completed_tasks: number;
  created_at: string;
};
export type Page<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
};
export type Dashboard = {
  total_projects: number;
  total_tasks: number;
  pending: number;
  in_progress: number;
  in_review: number;
  completed: number;
  overdue: number;
  completion_percentage: number;
  priorities: Record<string, number>;
  user_counts: (Record<Role, number> & { total: number }) | null;
  team: {
    id: number;
    name: string;
    total: number;
    pending: number;
    in_progress: number;
    in_review: number;
    completed: number;
    overdue: number;
    completion_percentage: number;
  }[];
  recent_tasks: Task[];
};
export type Comment = {
  id: number;
  author_id: number;
  author_name: string;
  body: string;
  created_at: string;
};
export type Activity = {
  id: number;
  actor_name: string;
  action: string;
  detail: string;
  created_at: string;
};

export const roles: Record<Role, string> = {
  admin: "Administrator",
  manager: "Project Manager",
  developer: "Developer",
};
export const statuses = ["Pending", "In Progress", "In Review", "Completed"];
export const priorities = ["Low", "Medium", "High", "Critical"];
export const projectStatuses = ["Planning", "Active", "On Hold", "Completed"];

export function taskTransitions(role: Role, status: string): string[] {
  if (role === "developer") {
    if (status === "Pending") return ["In Progress"];
    if (status === "In Progress") return ["In Review", "Pending"];
  }
  if (role === "manager") {
    if (status === "In Review") return ["Completed", "In Progress"];
    if (status === "Completed") return ["In Progress"];
  }
  return [];
}

export function taskStatusLabel(role: Role, status: string) {
  if (status === "In Progress")
    return role === "manager" ? "Request changes / reopen" : "Start work";
  if (status === "In Review") return "Submit for review";
  if (status === "Completed") return "Approve task";
  return "Move to pending";
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    credentials: "same-origin",
    signal,
    headers:
      body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    const errors = result.errors as
      { field: string; message: string }[] | undefined;
    throw new ApiError(
      response.status,
      errors
        ?.map((error) => `${error.field.split(".").at(-1)}: ${error.message}`)
        .join(". ") ||
        result.detail ||
        "Unable to complete the request.",
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export function dateLabel(value: string) {
  return new Date(
    value.length === 10 ? `${value}T00:00:00` : value,
  ).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export async function fetchAllPages<T>(
  path: string,
  signal: AbortSignal,
): Promise<Page<T>> {
  const separator = path.includes("?") ? "&" : "?";
  const load = (page: number) =>
    api<Page<T>>(
      `${path}${separator}page=${page}&page_size=100`,
      "GET",
      undefined,
      signal,
    );
  const first = await load(1);
  const remaining = await Promise.all(
    Array.from(
      { length: Math.max(0, Math.ceil(first.total / first.page_size) - 1) },
      (_, index) => load(index + 2),
    ),
  );
  const items = [first, ...remaining].flatMap((page) => page.items);
  return { ...first, items };
}

export function today() {
  return new Date().toLocaleDateString("en-CA");
}
export function initials(name: string) {
  return name
    .split(" ")
    .map((part) => part[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
}
export function message(error: unknown) {
  return error instanceof Error
    ? error.message
    : "Something went wrong. Please try again.";
}
