"use client";

import Link from "next/link";

import { StatusPanel } from "@/components/dashboard/status-panel";
import { BarList } from "@/components/desk/bar-list";
import { Notice, Panel, Problem } from "@/components/desk/states";
import { Skeleton } from "@/components/ui/skeleton";
import { usePoll } from "@/hooks/use-poll";
import { ago, escalation, label, minutes, number, percent, REASONS, rupees } from "@/lib/format";
import { fetchCases, fetchMetrics } from "@/services/desk";
import type { Metrics } from "@/types/desk";

export function Overview() {
  const metrics = usePoll("metrics", () => fetchMetrics("pilot"), 15000);
  const queue = usePoll("queue", () => fetchCases({ escalated: "true", per_page: "8" }), 15000);

  if (metrics.error && !metrics.data) {
    const retry = () => void Promise.all([metrics.refresh(), queue.refresh()]);
    return <Problem error={metrics.error} retry={retry} />;
  }
  if (!metrics.data) return <Skeleton className="h-96 w-full" />;
  const m = metrics.data;

  return (
    <div className="space-y-5">
      <Flow metrics={m} />
      <dl className="grid gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-2 xl:grid-cols-4">
        <Stat
          name="Rescued, of customers who replied"
          value={percent(m.rates.rescued_pct_of_replied)}
          note="TMS-confirmed slot, address or prepaid"
        />
        <Stat
          name="Median time to resolve"
          value={minutes(m.timings_min.median_contact_to_resolution)}
          note="From first message. Target under 2 hours"
        />
        <Stat
          name="Contacted within 30 min of ingest"
          value={percent(m.rates.contacted_within_30_min_of_ingest_pct)}
          note={`Median ${minutes(m.timings_min.median_ingest_to_contact)}`}
        />
        <Stat
          name="Cost per rescue"
          value={m.cost.per_rescue_inr === null ? "No data yet" : rupees(m.cost.per_rescue_inr)}
          note="Estimate from model usage. Threshold ₹10"
        />
      </dl>
      <div className="grid gap-5 xl:grid-cols-2">
        <Panel
          title="Needs the desk"
          note={`${number(m.totals.escalated)} ${m.totals.escalated === 1 ? "case" : "cases"} waiting for a person`}
        >
          {!queue.data?.data.length ? (
            <Notice>Nothing is waiting. Escalated cases will appear here.</Notice>
          ) : (
            <ul className="-my-2 divide-y divide-border">
              {queue.data.data.map((row) => (
                <li key={row.id}>
                  <Link
                    href={`/conversations?case=${row.id}`}
                    className="flex items-baseline justify-between gap-3 py-2.5 hover:underline"
                  >
                    <span className="min-w-0">
                      <span className="font-mono text-sm">{row.awb}</span>
                      <span className="block truncate text-sm text-muted-foreground">
                        {row.brand}: {escalation(row.escalation_reason)}
                      </span>
                    </span>
                    <span className="shrink-0 text-sm text-muted-foreground">
                      {ago(row.conversation?.last_message_at ?? row.attempted_at)}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        <Panel title="Cases by failure reason">
          <BarList
            unit="cases"
            rows={m.by_reason.map((g) => ({ name: label(REASONS, g.key), value: g.cases }))}
          />
        </Panel>
      </div>
      <StatusPanel />
    </div>
  );
}

function Flow({ metrics }: { metrics: Metrics }) {
  const t = metrics.totals;
  const steps = [
    ["NDRs received", t.cases],
    ["Contacted", t.contacted],
    ["Replied", t.customer_replied],
    ["Rescued", t.rescued],
  ] as const;
  const exits = [
    ["Waiting on customer", t.pending_conversations],
    ["Needs the desk", t.escalated],
    ["Returning to brand", t.rto_confirmed],
    ["Opted out", t.opted_out],
    ["Desk in control", t.human_takeovers],
  ] as const;
  return (
    <section aria-label="Case flow" className="rounded-md border border-border bg-card">
      <ol className="grid grid-cols-2 lg:grid-cols-4">
        {steps.map(([name, value], index) => (
          <li key={name} className="px-5 pt-4 pb-5">
            <p className="text-sm text-muted-foreground">{name}</p>
            <p className={`mt-1 text-3xl font-semibold ${index === 3 ? "text-primary" : ""}`}>
              {number(value)}
            </p>
            <div aria-hidden className="mt-3 h-1.5 rounded-full bg-track">
              <div
                className="h-full rounded-full bg-series"
                style={{ width: `${t.cases ? (100 * value) / t.cases : 0}%` }}
              />
            </div>
          </li>
        ))}
      </ol>
      <dl className="flex flex-wrap gap-x-8 gap-y-2 border-t border-border px-5 py-3 text-sm">
        {exits.map(([name, value]) => (
          <div key={name} className="flex gap-2">
            <dt className="text-muted-foreground">{name}</dt>
            <dd className="font-medium">{number(value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function Stat({ name, value, note }: { name: string; value: string; note?: string }) {
  return (
    <div className="bg-card px-5 py-4">
      <dt className="text-sm text-muted-foreground">{name}</dt>
      <dd className="mt-1 text-xl font-semibold">{value}</dd>
      {note ? <dd className="mt-1 text-sm text-muted-foreground">{note}</dd> : null}
    </div>
  );
}
