"use client";

import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ClipboardList,
  Layers3,
  LoaderCircle,
  X,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError, initials, message } from "@/lib/api";

export function Brand({ light = false }: { light?: boolean }) {
  return (
    <div className={`brand ${light ? "light" : ""}`}>
      <span className="brand-mark">
        <Layers3 size={22} strokeWidth={2.5} />
      </span>
      <span>
        TaskFlow<span className="brand-dot">.</span>
      </span>
    </div>
  );
}

export function Avatar({ name, size = "" }: { name: string; size?: string }) {
  const hue =
    [...name].reduce((sum, letter) => sum + letter.charCodeAt(0), 0) % 360;
  return (
    <span
      className={`avatar ${size}`}
      style={{
        background: `hsl(${hue} 64% 92%)`,
        color: `hsl(${hue} 45% 35%)`,
      }}
    >
      {initials(name)}
    </span>
  );
}

export function Badge({ text }: { text: string }) {
  return (
    <span className={`badge ${text.toLowerCase().replaceAll(" ", "-")}`}>
      <span />
      {text}
    </span>
  );
}
export function ErrorBox({ error }: { error: string }) {
  return error ? (
    <div role="alert" className="error-box">
      <AlertCircle size={17} />
      {error}
    </div>
  ) : null;
}
export function Success({ text }: { text: string }) {
  return text ? (
    <div role="status" className="success-box">
      <CheckCircle2 size={17} />
      {text}
    </div>
  ) : null;
}
export function Loading() {
  return (
    <div className="state-box">
      <LoaderCircle className="spin" size={28} />
      <p>Loading your workspace…</p>
    </div>
  );
}
export function Empty({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="state-box">
      <span className="empty-icon">
        <ClipboardList size={27} />
      </span>
      <h3>{title}</h3>
      <p>{description}</p>
    </div>
  );
}
export function Heading({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {action}
    </div>
  );
}
export function Modal({
  title,
  subtitle,
  onClose,
  children,
}: {
  title: string;
  subtitle: string;
  onClose: () => void;
  children: ReactNode;
}) {
  useEffect(() => {
    const listener = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", listener);
    return () => document.removeEventListener("keydown", listener);
  }, [onClose]);
  return (
    <div
      className="modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="modal-head">
          <div>
            <h2>{title}</h2>
            <p>{subtitle}</p>
          </div>
          <button
            className="icon-button"
            aria-label="Close dialog"
            onClick={onClose}
          >
            <X size={21} />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}
export function Pagination({
  page,
  total,
  size,
  onChange,
}: {
  page: number;
  total: number;
  size: number;
  onChange: (page: number) => void;
}) {
  return (
    <div className="pagination">
      <span>
        Showing {total ? (page - 1) * size + 1 : 0}–
        {Math.min(page * size, total)} of {total}
      </span>
      <div>
        <button
          className="icon-button border"
          aria-label="Previous page"
          disabled={page === 1}
          onClick={() => onChange(page - 1)}
        >
          <ArrowLeft size={16} />
        </button>
        <span>
          Page {page} of {Math.max(1, Math.ceil(total / size))}
        </span>
        <button
          className="icon-button border"
          aria-label="Next page"
          disabled={page * size >= total}
          onClick={() => onChange(page + 1)}
        >
          <ArrowRight size={16} />
        </button>
      </div>
    </div>
  );
}
function fetchResource<T>(path: string, signal: AbortSignal) {
  return api<T>(path, "GET", undefined, signal);
}

export function useResource<T>(
  path: string,
  refresh = 0,
  load: (path: string, signal: AbortSignal) => Promise<T> = fetchResource<T>,
) {
  const router = useRouter();
  const [state, setState] = useState<{
    data: T | null;
    error: string;
    loading: boolean;
    key: string;
  }>({ data: null, error: "", loading: true, key: "" });
  const key = `${path}:${refresh}`;
  useEffect(() => {
    const controller = new AbortController();
    load(path, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted)
          setState({ data, error: "", loading: false, key });
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) {
          router.replace("/login");
          return;
        }
        setState({ data: null, error: message(error), loading: false, key });
      });
    return () => controller.abort();
  }, [path, key, router, load]);
  return state.key === key ? state : { data: null, error: "", loading: true };
}
