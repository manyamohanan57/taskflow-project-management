"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ChevronRight,
  ClipboardList,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  UserRound,
  UsersRound,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError, message, roles, type User } from "@/lib/api";
import { Avatar, Brand, Empty, ErrorBox, Loading } from "./ui";
import { DashboardView } from "./dashboard";
import {
  ProfileView,
  ProjectDetail,
  ProjectsView,
  TaskDetail,
  TasksView,
  UsersView,
} from "./management";

export function Workspace({
  section,
  itemId,
}: {
  section: string;
  itemId?: string;
}) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [mobile, setMobile] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    api<User>("/auth/me", "GET", undefined, controller.signal)
      .then(setUser)
      .catch((err) => {
        if (controller.signal.aborted) return;
        if (err instanceof ApiError && err.status === 401)
          router.replace("/login");
        else setError(message(err));
      });
    return () => controller.abort();
  }, [router]);
  async function logout() {
    setSigningOut(true);
    setError("");
    try {
      await api("/auth/logout", "POST");
      router.replace("/login");
      router.refresh();
    } catch (err) {
      setError(message(err));
    } finally {
      setSigningOut(false);
    }
  }
  if (!user)
    return (
      <main className="initial-loading">
        {error ? <ErrorBox error={error} /> : <Loading />}
      </main>
    );
  const nav = [
    {
      label: "Overview",
      section: "dashboard",
      Icon: LayoutDashboard,
      href: "/workspace",
    },
    {
      label: "Projects",
      section: "projects",
      Icon: FolderKanban,
      href: "/workspace/projects",
    },
    {
      label: user.role === "developer" ? "My tasks" : "Tasks",
      section: "tasks",
      Icon: ClipboardList,
      href: "/workspace/tasks",
    },
    ...(user.role === "admin"
      ? [
          {
            label: "Team members",
            section: "users",
            Icon: UsersRound,
            href: "/workspace/users",
          },
        ]
      : []),
  ];
  const active =
    nav.find((item) => item.section === section)?.label || "My profile";
  return (
    <div className="workspace">
      <aside className={`sidebar ${mobile ? "open" : ""}`}>
        <div className="sidebar-brand">
          <Brand />
          <button
            className="mobile-close icon-button"
            aria-label="Close navigation"
            onClick={() => setMobile(false)}
          >
            <X size={20} />
          </button>
        </div>
        <div className="workspace-selector">
          <div className="workspace-avatar">T</div>
          <div>
            <strong>TaskFlow Workspace</strong>
            <small>{roles[user.role]}</small>
          </div>
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {nav.map(({ label, section: key, Icon, href }) => (
            <Link
              key={key}
              href={href}
              onClick={() => setMobile(false)}
              className={`nav-link ${section === key ? "active" : ""}`}
            >
              <Icon size={20} /> {label}
            </Link>
          ))}
        </nav>
        <div className="nav-label account-label">ACCOUNT</div>
        <Link
          href="/workspace/profile"
          onClick={() => setMobile(false)}
          className={`nav-link ${section === "profile" ? "active" : ""}`}
        >
          <UserRound size={20} /> My profile
        </Link>
        <div className="sidebar-bottom">
          <div className="sidebar-user">
            <Avatar name={user.name} />
            <div>
              <strong>{user.name}</strong>
              <small>{roles[user.role]}</small>
            </div>
            <button
              onClick={logout}
              disabled={signingOut}
              className="icon-button"
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut size={19} />
            </button>
          </div>
        </div>
      </aside>
      {mobile && (
        <button
          className="mobile-overlay"
          onClick={() => setMobile(false)}
          aria-label="Close navigation"
        />
      )}
      <div className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="menu-button icon-button"
              aria-label="Open navigation"
              onClick={() => setMobile(true)}
            >
              <Menu size={24} />
            </button>
            <span>Workspace</span>
            <ChevronRight size={15} />
            <strong>{active}</strong>
            {itemId && (
              <>
                <ChevronRight size={15} />
                <strong>Details</strong>
              </>
            )}
          </div>
          <Link href="/workspace/profile" className="top-profile">
            <Avatar name={user.name} />
            <span>{user.name}</span>
            <ChevronRight size={15} />
          </Link>
        </header>
        <main className="content">
          <ErrorBox error={error} />
          {section === "dashboard" ? (
            <DashboardView user={user} />
          ) : section === "projects" ? (
            itemId ? (
              <ProjectDetail key={itemId} user={user} id={itemId} />
            ) : (
              <ProjectsView user={user} />
            )
          ) : section === "tasks" ? (
            itemId ? (
              <TaskDetail key={itemId} user={user} id={itemId} />
            ) : (
              <TasksView user={user} />
            )
          ) : section === "users" && user.role === "admin" ? (
            <UsersView />
          ) : section === "profile" ? (
            <ProfileView user={user} onUpdated={setUser} />
          ) : (
            <Empty
              title="Page unavailable"
              description="Choose a page from your workspace navigation."
            />
          )}
        </main>
      </div>
    </div>
  );
}
