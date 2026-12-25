"use client";

import { Panel } from "@/components/desk/states";
import { usePoll } from "@/hooks/use-poll";
import { ago, number, olderThan } from "@/lib/format";
import { cn } from "@/lib/utils";
import { fetchWorker } from "@/services/desk";
import { fetchHealth } from "@/services/health";
import type { WorkerStatus } from "@/types/desk";

type Level = "good" | "warning" | "critical" | "unknown";
type Line = { name: string; text: string; note?: string; level: Level };
const DOT: Record<Level, string> = {
  good: "bg-good",
  warning: "bg-warning",
  critical: "bg-critical",
  unknown: "bg-input",
};

function workerLines(data: WorkerStatus): Line[] {
  const { ingestion: feed, jobs, model } = data;
  const stopped = olderThan(feed.updated_at, 10);
  const waiting = Object.values(jobs).reduce((sum, states) => sum + (states.pending ?? 0), 0);
  const failed = Object.values(jobs).reduce((sum, states) => sum + (states.failed ?? 0), 0);
  const share = model.recent_calls ? model.recent_ok / model.recent_calls : 0;
  return [
    {
      name: "Worker",
      text: stopped ? "Stopped" : "Running",
      note: stopped ? "New NDRs and reminders are on hold" : undefined,
      level: stopped ? "critical" : "good",
    },
    {
      name: "TMS poll",
      text: feed.last_completed_at ? `Completed ${ago(feed.last_completed_at)}` : "Not run yet",
      note: feed.status === "failed" ? "The last poll failed and will resume" : undefined,
      level: feed.status === "failed" ? "warning" : stopped ? "critical" : "good",
    },
    {
      name: "Queue",
      text: data.overdue_queues ? "Falling behind" : `${number(waiting)} scheduled`,
      note: failed ? `${number(failed)} could not be finished` : undefined,
      level: data.overdue_queues ? "critical" : failed ? "warning" : "good",
    },
    !model.configured
      ? { name: "Gemini", text: "No key", note: "Local rules read messages", level: "warning" }
      : !model.recent_calls
        ? { name: "Gemini", text: "Not used yet", level: "unknown" }
        : {
            name: "Gemini",
            text: `${model.recent_ok} of the last ${model.recent_calls} calls answered`,
            note: share < 0.8 ? "Local rules step in when it does not answer" : undefined,
            level: share >= 0.8 ? "good" : "warning",
          },
  ];
}

export function SystemHealth() {
  const health = usePoll("health", fetchHealth, 30000);
  const worker = usePoll("worker", fetchWorker, 15000);
  const lines: Line[] = [
    health.error
      ? { name: "API", text: "Not reachable", level: "critical" }
      : !health.data
        ? { name: "Database", text: "Checking", level: "unknown" }
        : {
            name: "Database",
            text: health.data.database.connected ? "Connected" : "Not connected",
            level: health.data.database.connected ? "good" : "critical",
          },
    ...(worker.data
      ? workerLines(worker.data)
      : [{ name: "Worker", text: "Checking", level: "unknown" } as Line]),
  ];
  return (
    <Panel title="System">
      <dl className="space-y-2.5 text-sm">
        {lines.map((line) => (
          <div key={line.name} className="grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-3">
            <dt className="text-muted-foreground">{line.name}</dt>
            <dd>
              <span className="flex items-center gap-2">
                <span aria-hidden className={cn("size-2 shrink-0 rounded-full", DOT[line.level])} />
                {line.text}
              </span>
              {line.note ? (
                <span className="block pl-4 text-muted-foreground">{line.note}</span>
              ) : null}
            </dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}
