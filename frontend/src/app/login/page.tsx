"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { errorText, useI18n } from "@/lib/i18n";

export default function LoginPage() {
  const router = useRouter();
  const { t } = useI18n();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  // Keep the error itself, not its text, so it re-translates if the language changes.
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (mode === "register") await api.register(email, password);
      await api.login(email, password);
      router.push("/jobs");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  function errorMessage(err: unknown): string {
    if (err instanceof ApiError && err.status === 401) return t("wrongCredentials");
    if (err instanceof ApiError && err.status === 409) return t("emailTaken");
    return errorText(err, t);
  }

  return (
    <div className="card" style={{ maxWidth: 420, margin: "40px auto" }}>
      <h1>{mode === "login" ? t("loginTitle") : t("registerTitle")}</h1>
      <p className="muted">{t("tagline")}</p>

      {error !== null && (
        <div className="alert error" role="alert">
          {errorMessage(error)}
        </div>
      )}

      <form onSubmit={submit}>
        <div className="field">
          <label htmlFor="email">{t("email")}</label>
          <input
            id="email"
            type="email"
            dir="ltr"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="password">{t("password")}</label>
          <input
            id="password"
            type="password"
            dir="ltr"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            minLength={mode === "register" ? 8 : undefined}
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {mode === "register" && <p className="muted">{t("passwordHint")}</p>}
        </div>
        <div className="spread">
          <button className="button" type="submit" disabled={busy}>
            {busy ? t("wait") : mode === "login" ? t("loginButton") : t("registerButton")}
          </button>
          <button
            type="button"
            className="button secondary"
            onClick={() => setMode(mode === "login" ? "register" : "login")}
          >
            {mode === "login" ? t("noAccount") : t("haveAccount")}
          </button>
        </div>
      </form>
    </div>
  );
}
