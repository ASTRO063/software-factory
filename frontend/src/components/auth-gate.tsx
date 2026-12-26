"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { API_URL, LOGGED_OUT, api, post, type User } from "@/lib/api";
import { Button, Card, ErrorBox, Field, inputClass } from "./ui";

const AuthContext = createContext<{ user: User; logout: () => void } | null>(null);

export function useAuth() {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth must be used inside AuthGate");
  return auth;
}

/** Shows the login form until there is a session. The API enforces access; this only picks the UI. */
export function AuthGate({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>();  // undefined = still checking
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const onLoggedOut = () => setUser(null);
    window.addEventListener(LOGGED_OUT, onLoggedOut);
    api<User>("/auth/me").then(setUser, (e) => {
      setUser(null);
      if (e instanceof TypeError) setError(`Can't reach the API at ${API_URL}`);
    });
    return () => window.removeEventListener(LOGGED_OUT, onLoggedOut);
  }, []);

  const logout = useCallback(async () => {
    try {
      await post("/auth/logout");
      setUser(null);
    } catch {
      window.alert("Could not log out. Check that the backend is running and try again.");
    }
  }, []);

  if (user === undefined) return <div className="m-auto text-muted">Loading…</div>;
  if (user === null) return <LoginForm initialError={error} onLogin={setUser} />;
  return <AuthContext value={{ user, logout }}>{children}</AuthContext>;
}

function LoginForm({ initialError, onLogin }: { initialError: string | null; onLogin: (u: User) => void }) {
  const [error, setError] = useState(initialError);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError(null);
    try {
      onLogin(await post<User>("/auth/login", { email: form.get("email"), password: form.get("password") }));
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      setError(
        err instanceof TypeError ? `Can't reach the API at ${API_URL}`
          : message.startsWith("401") ? "Wrong email or password"
          : message.startsWith("429") ? "Too many failed logins. Try again in 15 minutes."
          : message,
      );
      setBusy(false);
    }
  }

  return (
    <main className="m-auto w-full max-w-sm p-6">
      <h1 className="mb-4 text-xl font-semibold">🏭 Software Factory</h1>
      <Card>
        <ErrorBox error={error} />
        <form onSubmit={submit}>
          <Field label="Email"><input name="email" type="email" autoComplete="username" required className={inputClass} /></Field>
          <Field label="Password"><input name="password" type="password" autoComplete="current-password" required className={inputClass} /></Field>
          <Button type="submit" disabled={busy}>{busy ? "Logging in…" : "Log in"}</Button>
        </form>
      </Card>
    </main>
  );
}
