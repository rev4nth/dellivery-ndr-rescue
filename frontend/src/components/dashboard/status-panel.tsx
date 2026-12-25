"use client";

import { Skeleton } from "@/components/ui/skeleton";
import { useHealth } from "@/hooks/use-health";

export function StatusPanel() {
  const health = useHealth();

  if (health.status === "loading") return <Skeleton className="h-14 w-full" />;
  if (health.status === "error") {
    return (
      <p role="alert" className="rounded-md border border-critical/40 bg-card p-4 text-sm">
        {health.message}
      </p>
    );
  }

  const { data } = health;
  const items = [
    {
      label: "API",
      value: data.status === "ok" ? "Running" : data.status,
      ok: data.status === "ok",
    },
    {
      label: "Database",
      value: data.database.connected ? "Connected" : data.database.detail,
      ok: data.database.connected,
    },
    { label: "TMS key", value: data.tms.configured ? "Set" : "Missing", ok: data.tms.configured },
    { label: "Model key", value: data.llm.configured ? "Set" : "Missing", ok: data.llm.configured },
  ];
  return (
    <section
      aria-label="Platform status"
      className="flex flex-wrap gap-x-8 gap-y-2 rounded-md border border-border bg-card px-5 py-3 text-sm"
    >
      {items.map((item) => (
        <p key={item.label} className="flex items-center gap-2">
          <span
            aria-hidden
            className={`size-2 rounded-full ${item.ok ? "bg-good" : "bg-critical"}`}
          />
          <span className="text-muted-foreground">{item.label}</span>
          {item.value}
        </p>
      ))}
    </section>
  );
}
