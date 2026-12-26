"use client";

import { Panel } from "@/components/desk/states";
import { usePoll } from "@/hooks/use-poll";
import { ago, number, olderThan } from "@/lib/format";
import { cn } from "@/lib/utils";
import { fetchWorker } from "@/services/desk";
import { fetchHealth } from "@/services/health";
import type { AiProvider, WorkerStatus } from "@/types/desk";

type Level = "good" | "warning" | "critical" | "unknown";
type Line = { name: string; text: string; note?: string; level: Level };
const RULES = "Local rules read messages";
const PROVIDERS: Record<string, string> = { gemini: "Gemini", groq: "Groq" };
const REASONS: Record<string, string> = {
  HTTP_429: "Limit reached",
  HTTP_401: "Key refused",
  HTTP_403: "Key refused",
  HTTP_404: "Model retired",
  HTTP_503: "Overloaded",
};
const duration = (seconds: number) =>
  seconds < 90 ? `${seconds} s` : `${Math.round(seconds / 60)} min`;
const DOT: Record<Level, string> = {
  good: "bg-good",
  warning: "bg-warning",
  critical: "bg-critical",
  unknown: "bg-input",
};

function workerLines(data: WorkerStatus): Line[] {
  const { ingestion: feed, jobs } = data;
  const stopped = olderThan(feed.updated_at, 10);
  const waiting = Object.values(jobs).reduce((sum, states) => sum + (states.pending ?? 0), 0);
  const failed = Object.values(jobs).reduce((sum, states) => sum + (states.failed ?? 0), 0);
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
  ];
}

/** Older backends report only the Gemini totals. */
function aiLines({ model, providers }: WorkerStatus): Line[] {
  if (!model.configured) return [{ name: "AI", text: "No key", note: RULES, level: "warning" }];
  const list: AiProvider[] = providers ?? [
    { ...model, name: "gemini", median_ms: null, models: [] },
  ];
  return list.map((provider, index) => {
    const next = list[index + 1];
    const name = PROVIDERS[provider.name] ?? provider.name;
    const down = provider.models.filter((item) => item.state !== "ready");
    const backup = next ? `${PROVIDERS[next.name] ?? next.name} steps in` : RULES;
    if (provider.models.length && down.length === provider.models.length) {
      const wait = Math.min(...down.map((item) => item.retry_in_seconds ?? 0));
      const why = REASONS[down[0].reason ?? ""] ?? "Not answering";
      return {
        name,
        text: wait ? `${why}, next try in ${duration(wait)}` : `${why}, trying again`,
        note: backup,
        level: "warning",
      };
    }
    if (!provider.recent_calls)
      return {
        name,
        text: index ? "Standing by" : "Not used yet",
        level: index ? "good" : "unknown",
      };
    const share = provider.recent_ok / provider.recent_calls;
    const speed = provider.median_ms ? `, ${(provider.median_ms / 1000).toFixed(1)} s` : "";
    return {
      name,
      text: `${provider.recent_ok} of the last ${provider.recent_calls} calls answered${speed}`,
      note: share < 0.8 ? `${backup} when it does not answer` : undefined,
      level: share >= 0.8 ? "good" : "warning",
    };
  });
}

function redisLine({ redis }: WorkerStatus): Line[] {
  if (!redis?.configured) return [];
  return [
    redis.connected
      ? { name: "Redis", text: `Connected, ${redis.latency_ms} ms`, level: "good" }
      : {
          name: "Redis",
          text: "Not reachable",
          note: "Everything still works, with a fixed TMS share per process",
          level: "warning",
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
      ? [...workerLines(worker.data), ...redisLine(worker.data), ...aiLines(worker.data)]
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
