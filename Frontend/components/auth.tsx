"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Check,
  ChevronDown,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  UserRound,
  Workflow,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, message } from "@/lib/api";
import { Brand, ErrorBox, Success } from "./ui";

const callingCodes = [
  { code: "+91", flag: "🇮🇳", label: "India" },
  { code: "+1", flag: "🇺🇸", label: "United States and Canada" },
  { code: "+44", flag: "🇬🇧", label: "United Kingdom" },
  { code: "+61", flag: "🇦🇺", label: "Australia" },
  { code: "+49", flag: "🇩🇪", label: "Germany" },
  { code: "+33", flag: "🇫🇷", label: "France" },
  { code: "+65", flag: "🇸🇬", label: "Singapore" },
  { code: "+971", flag: "🇦🇪", label: "United Arab Emirates" },
];

const passwordRules = [
  { label: "5+ characters", matches: (value: string) => Array.from(value).length >= 5 },
  { label: "1 uppercase letter", matches: (value: string) => /\p{Lu}/u.test(value) },
  { label: "1 number", matches: (value: string) => /[0-9]/.test(value) },
  { label: "1 special character", matches: (value: string) => /[\p{P}\p{S}]/u.test(value) },
];

function PasswordField({
  confirmation = false,
  registration = false,
  onChange,
}: {
  confirmation?: boolean;
  registration?: boolean;
  onChange?: (value: string) => void;
}) {
  const [visible, setVisible] = useState(false);
  const label = confirmation ? "Confirm password" : "Password";
  return (
    <label>
      <span className="auth-field-label">{label}</span>
      <div className="input-icon">
        <LockKeyhole size={18} aria-hidden="true" />
        <input
          name={confirmation ? "confirm_password" : "password"}
          type={visible ? "text" : "password"}
          autoComplete={registration ? "new-password" : "current-password"}
          required
          minLength={registration ? 5 : 1}
          maxLength={128}
          placeholder={
            confirmation
              ? "Re-enter your password"
              : registration
                ? "Create a strong password"
                : "Enter your password"
          }
          aria-describedby={registration && !confirmation ? "signup-password-rules" : undefined}
          onChange={(event) => onChange?.(event.target.value)}
        />
        <button
          type="button"
          className="icon-button"
          aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}
          onClick={() => setVisible((value) => !value)}
        >
          {visible ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
    </label>
  );
}

function RegistrationContactFields() {
  const [code, setCode] = useState("+91");
  const country = callingCodes.find((option) => option.code === code);
  return (
    <>
      <div className="form-row signup-name-row">
        <label>
          <span className="auth-field-label">First name</span>
          <div className="input-icon">
            <UserRound size={18} aria-hidden="true" />
            <input name="first_name" autoComplete="given-name" required maxLength={49} placeholder="John" />
          </div>
        </label>
        <label>
          <span className="auth-field-label">Last name</span>
          <div className="input-icon">
            <UserRound size={18} aria-hidden="true" />
            <input name="last_name" autoComplete="family-name" required maxLength={50} placeholder="Doe" />
          </div>
        </label>
      </div>
      <div className="signup-phone-field">
        <label id="signup-phone-label" className="auth-field-label" htmlFor="signup-phone">
          Phone number
        </label>
        <div className="input-icon signup-phone">
          <div className="signup-dial-picker">
            <span aria-hidden="true">{country?.flag ?? "🌐"}</span>
            <ChevronDown size={13} aria-hidden="true" />
            <select
              aria-label="Phone country code"
              name="country_code"
              value={code}
              onChange={(event) => setCode(event.target.value)}
            >
              {callingCodes.map((option) => (
                <option key={option.code} value={option.code}>
                  {option.label} ({option.code})
                </option>
              ))}
              <option value="other">Other country or region</option>
            </select>
          </div>
          {country ? (
            <span className="signup-dial-code" id="signup-dial-code">
              {country.code}
            </span>
          ) : (
            <input
              className="signup-custom-code"
              name="custom_country_code"
              autoComplete="tel-country-code"
              aria-label="International dialing code"
              type="tel"
              inputMode="tel"
              maxLength={4}
              placeholder="+00"
              required
            />
          )}
          <input
            id="signup-phone"
            name="phone"
            autoComplete="tel-national"
            aria-describedby={country ? "signup-dial-code" : undefined}
            type="tel"
            inputMode="tel"
            maxLength={24}
            placeholder="Enter phone number"
            required
          />
        </div>
      </div>
    </>
  );
}

export function AuthScreen({
  mode,
  registered = false,
}: {
  mode: "login" | "register";
  registered?: boolean;
}) {
  const registration = mode === "register";
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [password, setPassword] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      if (registration) {
        const firstName = String(values.first_name).trim();
        const lastName = String(values.last_name).trim();
        const chosenPassword = String(values.password);
        const callingCode = values.country_code === "other"
          ? String(values.custom_country_code).trim()
          : String(values.country_code);
        const phone = callingCode + String(values.phone).replace(/[\s().-]/g, "");
        if (!firstName || !lastName) {
          setError("Enter your first and last name.");
          return;
        }
        if (!/^\+[1-9][0-9]{0,2}$/.test(callingCode) || !/^\+[1-9][0-9]{7,14}$/.test(phone)) {
          setError("Enter a valid phone number with its country code.");
          return;
        }
        if (!passwordRules.every((rule) => rule.matches(chosenPassword.trim()))) {
          setError("Your password must meet all four requirements.");
          return;
        }
        if (chosenPassword !== values.confirm_password) {
          setError("The passwords do not match.");
          return;
        }
        await api("/auth/register", "POST", {
          name: `${firstName} ${lastName}`,
          phone,
          email: values.email,
          password: chosenPassword,
        });
        router.replace("/login?registered=1");
        return;
      }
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
        <div className={registration ? "auth-form signup-form" : "auth-form"}>
          <div className="mobile-brand">
            <Brand />
          </div>
          <h1>{registration ? "Create your account" : "Welcome back!"}</h1>
          <p className="muted">
            {registration
              ? "Join your team and start making progress."
              : "Sign in to your TaskFlow workspace."}
          </p>
          <form onSubmit={submit} className={registration ? "form-stack signup-fields" : "form-stack"}>
            <Success text={registered && !error ? "Account created. Sign in to continue." : ""} />
            <ErrorBox error={error} />
            {registration && <RegistrationContactFields />}
            <label>
              <span className="auth-field-label">Email address</span>
              <div className="input-icon">
                <Mail size={18} />
                <input
                  name="email"
                  type="email"
                  autoComplete={registration ? "email" : "username"}
                  required
                  placeholder={registration ? "name@company.com" : "you@company.com"}
                />
              </div>
            </label>
            <PasswordField registration={registration} onChange={registration ? setPassword : undefined} />
            {registration && (
              <>
                <ul id="signup-password-rules" className="signup-password-rules" aria-label="Password requirements">
                  {passwordRules.map((rule) => {
                    const met = rule.matches(password.trim());
                    return (
                      <li key={rule.label} className={met ? "met" : ""}>
                        <span className="signup-rule-icon" aria-hidden="true">
                          {met && <Check size={11} />}
                        </span>
                        {rule.label}
                        <span className="signup-sr-only">{met ? " met" : " not met"}</span>
                      </li>
                    );
                  })}
                </ul>
                <PasswordField registration confirmation />
              </>
            )}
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
