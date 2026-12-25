"use client";

import { Eye, EyeOff, LoaderCircle } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Wordmark } from "@/components/layout/wordmark";
import { Button } from "@/components/ui/button";
import { FIELD } from "@/components/desk/states";
import { useSessionEnded } from "@/hooks/use-session";
import { signIn } from "@/lib/session";
import { checkToken } from "@/services/desk";
import { ApiError } from "@/services/api-client";

export function SignIn() {
  const ended = useSessionEnded();
  const [name, setName] = useState("");
  const [token, setToken] = useState("");
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim() || !token.trim()) {
      setProblem(!name.trim() ? "Enter your name." : "Enter the operator token.");
      return;
    }
    setBusy(true);
    setProblem("");
    try {
      await checkToken(token.trim());
      signIn(token.trim(), name.trim());
    } catch (cause) {
      const wrong = cause instanceof ApiError && cause.status === 401;
      setProblem(
        wrong
          ? "This token is not correct. Copy it again without spaces."
          : cause instanceof Error
            ? cause.message
            : "Sign-in failed. Try again.",
      );
      setBusy(false);
    }
  };

  return (
    <main className="grid min-h-dvh bg-card lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div className="flex flex-col justify-between gap-12 px-6 py-8 sm:px-12 lg:px-16 lg:py-12">
        <Wordmark />
        <form onSubmit={submit} noValidate className="w-full max-w-sm">
          <h1 className="text-2xl font-semibold tracking-tight">Sign in to the console</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            {ended
              ? "Your session ended because the token no longer works. Sign in again."
              : "The console shows customer data, so it needs the operator token."}
          </p>
          <label htmlFor="operator-name" className="mt-8 block text-sm font-medium">
            Your name
          </label>
          <input
            id="operator-name"
            autoComplete="name"
            className={`${FIELD} mt-1.5 h-11 w-full`}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <p className="mt-1.5 text-sm text-muted-foreground">
            Shown to colleagues when you take over a chat.
          </p>
          <label htmlFor="ops-token" className="mt-5 block text-sm font-medium">
            Operator token
          </label>
          <div className="relative mt-1.5">
            <input
              id="ops-token"
              type={visible ? "text" : "password"}
              autoComplete="current-password"
              spellCheck={false}
              aria-invalid={Boolean(problem)}
              aria-describedby="sign-in-problem"
              className={`${FIELD} h-11 w-full pr-12 font-mono`}
              value={token}
              onChange={(event) => setToken(event.target.value)}
            />
            <button
              type="button"
              aria-label={visible ? "Hide token" : "Show token"}
              onClick={() => setVisible(!visible)}
              className="absolute inset-y-0 right-0 grid w-11 place-items-center rounded-md text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {visible ? (
                <EyeOff aria-hidden className="size-4" />
              ) : (
                <Eye aria-hidden className="size-4" />
              )}
            </button>
          </div>
          <p id="sign-in-problem" role="alert" className="mt-2 min-h-5 text-sm text-critical">
            {problem}
          </p>
          <Button type="submit" className="mt-3 h-11 w-full" disabled={busy}>
            {busy ? <LoaderCircle aria-hidden className="animate-spin" /> : null}
            {busy ? "Checking the token" : "Sign in"}
          </Button>
        </form>
        <p className="text-sm text-muted-foreground">
          The token stays in this tab and is removed when you close it.
        </p>
      </div>
      <Route />
    </main>
  );
}

/** What the product does, drawn as the route a failed parcel takes. */
function Route() {
  const stops = [
    ["Delivery fails", "The courier marks the attempt in the TMS."],
    ["Customer is contacted", "In English, Hindi, Hinglish or Tamil."],
    ["A fix is agreed", "New slot, corrected address or online payment."],
    ["TMS confirms", "Read back before the customer is told."],
  ];
  return (
    <aside
      aria-label="How a parcel is rescued"
      className="hidden flex-col justify-center bg-primary px-16 text-primary-foreground lg:flex"
    >
      <ol className="max-w-md">
        {stops.map(([title, text], index) => (
          <li key={title} className="relative pb-12 pl-10 last:pb-0">
            {index < stops.length - 1 ? (
              <span
                aria-hidden
                className={`absolute top-4 bottom-0 left-[7px] w-0.5 ${index === 0 ? "border-l-2 border-dashed border-white/50" : "bg-white/50"}`}
              />
            ) : null}
            <span
              aria-hidden
              className={`absolute top-1 left-0 size-4 rounded-full border-2 border-white ${index === stops.length - 1 ? "bg-white" : "bg-primary"}`}
            />
            <p className="text-lg leading-6 font-medium">{title}</p>
            <p className="mt-1 text-white/80">{text}</p>
          </li>
        ))}
      </ol>
    </aside>
  );
}
