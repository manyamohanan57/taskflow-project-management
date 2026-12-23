"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Check,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  UserRound,
  Workflow,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, message } from "@/lib/api";
import { Brand, ErrorBox } from "./ui";

export function AuthScreen({ mode }: { mode: "login" | "register" }) {
  const registration = mode === "register";
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      if (registration) await api("/auth/register", "POST", values);
      await api("/auth/login", "POST", {
        email: values.email,
        password: values.password,
      });
      router.replace("/workspace");
      router.refresh();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth-layout">
      <section className="auth-side">
        <Brand light />
        <div className="auth-story">
          <div className="auth-emblem">
            <Workflow size={40} />
          </div>
          <h1>
            Good work
            <br />
            flows together.
          </h1>
          <p>
            One workspace to plan projects, organize your team and turn great
            ideas into completed work.
          </p>
          <div className="auth-features">
            {[
              "Clear ownership for every task",
              "Real-time progress across projects",
              "A workspace built for collaboration",
            ].map((text) => (
              <div key={text}>
                <span>
                  <Check size={17} />
                </span>
                {text}
              </div>
            ))}
          </div>
        </div>
        <div className="auth-footer">TaskFlow · Project & team management</div>
      </section>
      <section className="auth-main">
        <div className="auth-form">
          <div className="mobile-brand">
            <Brand />
          </div>
          <h1>{registration ? "Create your account" : "Welcome back!"}</h1>
          <p className="muted">
            {registration
              ? "Join your team and start making progress."
              : "Sign in to your TaskFlow workspace."}
          </p>
          <form onSubmit={submit} className="form-stack">
            <ErrorBox error={error} />
            {registration && (
              <label>
                Full name
                <div className="input-icon">
                  <UserRound size={18} />
                  <input
                    name="name"
                    autoComplete="name"
                    required
                    minLength={2}
                    placeholder="Alex Morgan"
                  />
                </div>
              </label>
            )}
            <label>
              Email address
              <div className="input-icon">
                <Mail size={18} />
                <input
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                  placeholder="you@company.com"
                />
              </div>
            </label>
            <label>
              Password
              <div className="input-icon">
                <LockKeyhole size={18} />
                <input
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete={
                    registration ? "new-password" : "current-password"
                  }
                  required
                  minLength={registration ? 8 : 1}
                  maxLength={128}
                  placeholder={
                    registration
                      ? "At least 8 characters"
                      : "Enter your password"
                  }
                />
                <button
                  type="button"
                  className="icon-button"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </label>
            <button className="primary full" disabled={busy}>
              {busy
                ? "Please wait…"
                : registration
                  ? "Create account"
                  : "Sign in"}
              <ArrowRight size={18} />
            </button>
          </form>
          <p className="auth-switch">
            {registration ? "Already have an account?" : "New to TaskFlow?"}{" "}
            <Link href={registration ? "/login" : "/register"}>
              {registration ? "Sign in" : "Create an account"}
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
