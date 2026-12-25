"use client";

import { usePoll } from "@/hooks/use-poll";
import { ago } from "@/lib/format";
import { fetchWorker } from "@/services/desk";

export function Topbar() {
  const { data, error } = usePoll("worker", fetchWorker, 15000);
  const feed = data?.ingestion;
  const failed = Boolean(error) || feed?.status === "failed";
  let text = "Checking the NDR feed";
  if (error?.status === 401) text = "Sign in to see the NDR feed";
  else if (error) text = "Cannot reach the API";
  else if (feed?.status === "never_run") text = "The worker has not run yet";
  else if (feed?.status === "failed") text = "The last NDR poll failed and will resume";
  else if (feed) text = `NDR feed updated ${ago(feed.updated_at)}`;

  return (
    <header className="flex items-center justify-between gap-4 border-b border-border bg-card px-4 py-3 md:px-6">
      <p className="text-sm font-medium">Operations console</p>
      <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
        <span
          aria-hidden
          className={`size-2 rounded-full ${failed ? "bg-critical" : data ? "bg-good" : "bg-input"}`}
        />
        {text}
      </p>
    </header>
  );
}
