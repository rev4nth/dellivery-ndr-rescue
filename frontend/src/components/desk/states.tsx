"use client";

import { useState, type FormEvent, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { setOpsToken, type ApiError } from "@/services/api-client";

export const FIELD =
  "h-9 rounded-md border border-input bg-card px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/40";

export function Panel({
  title,
  note,
  children,
}: {
  title: string;
  note?: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-md border border-border bg-card">
      <header className="border-b border-border px-4 py-3">
        <h3 className="text-sm font-semibold">{title}</h3>
        {note ? <p className="mt-0.5 text-sm text-muted-foreground">{note}</p> : null}
      </header>
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Notice({ children }: { children: ReactNode }) {
  return <p className="px-4 py-10 text-center text-sm text-muted-foreground">{children}</p>;
}

/** Shows the sign-in form for 401 and a plain message with a retry for anything else. */
export function Problem({ error, retry }: { error: ApiError; retry: () => void }) {
  const [token, setToken] = useState("");
  if (error.status !== 401) {
    return (
      <div role="alert" className="rounded-md border border-critical/40 bg-card p-4 text-sm">
        <p>{error.message}</p>
        <Button variant="outline" className="mt-3" onClick={retry}>
          Try again
        </Button>
      </div>
    );
  }
  const submit = (event: FormEvent) => {
    event.preventDefault();
    setOpsToken(token.trim());
    retry();
  };
  return (
    <form onSubmit={submit} className="max-w-sm rounded-md border border-border bg-card p-4">
      <label htmlFor="ops-token" className="text-sm font-medium">
        Operator token
      </label>
      <p className="mt-1 text-sm text-muted-foreground">
        The console shows customer data. Enter the token your administrator gave you.
      </p>
      <div className="mt-3 flex gap-2">
        <input
          id="ops-token"
          type="password"
          autoComplete="current-password"
          className={`${FIELD} flex-1`}
          value={token}
          onChange={(event) => setToken(event.target.value)}
        />
        <Button type="submit" size="lg" disabled={!token.trim()}>
          Sign in
        </Button>
      </div>
    </form>
  );
}
