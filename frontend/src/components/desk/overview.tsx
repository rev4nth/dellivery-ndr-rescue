"use client";

import { CircleCheckBig } from "lucide-react";
import Link from "next/link";

import { BarList } from "@/components/desk/bar-list";
import { Empty, Loading, Panel, Problem, Stale } from "@/components/desk/states";
import { SystemHealth } from "@/components/desk/system-health";
import { Trend } from "@/components/desk/trend";
import { PageHeader } from "@/components/layout/page-header";
import { usePoll } from "@/hooks/use-poll";
import {
  ago,
  escalation,
  eventDetail,
  eventName,
  label,
  LANGUAGES,
  minutes,
  number,
  percent,
  REASONS,
  rupees,
} from "@/lib/format";
import { cn } from "@/lib/utils";
import { fetchActivity, fetchCases, fetchMetrics } from "@/services/desk";
import type { Activity, CaseRow, Metrics } from "@/types/desk";

export function Overview() {
  const metrics = usePoll("metrics", () => fetchMetrics("pilot"), 30000);
  const queue = usePoll("queue", () => fetchCases({ escalated: "true", per_page: "5" }), 15000);
  const activity = usePoll("activity", fetchActivity, 15000);
  const m = metrics.data;

  return (
    <>
      <PageHeader title="Overview" description="Failed cash-on-delivery parcels in the pilot" />
      {metrics.error && !m ? (
        <Problem error={metrics.error} retry={metrics.refresh} />
      ) : !m ? (
        <Loading />
      ) : (
        <>
          {metrics.error ? <Stale /> : null}
          <div className="space-y-5">
            <Figures metrics={m} />
            <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(20rem,1fr)]">
              <div className="space-y-5">
                <DeskQueue rows={queue.data?.data} total={m.totals.escalated} />
                <Panel title="Activity over time">
                  <Trend trend={m.trend} />
                </Panel>
                <div className="grid gap-5 lg:grid-cols-2">
                  <Panel title="Why deliveries failed">
                    <BarList
                      unit="cases"
                      total={m.totals.cases}
                      rows={m.by_reason.map((g) => ({
                        name: label(REASONS, g.key),
                        value: g.cases,
                      }))}
                    />
                  </Panel>
                  <Panel title="Language of the conversation">
                    <BarList
                      unit="conversations"
                      total={m.totals.contacted}
                      rows={m.by_language_performance.map((g) => ({
                        name: label(LANGUAGES, g.key),
                        value: g.cases,
                      }))}
                    />
                  </Panel>
                </div>
              </div>
              <div className="space-y-5">
                <SystemHealth />
                <Recent rows={activity.data} />
              </div>
            </div>
          </div>
        </>
      )}
    </>
  );
}

/** The path of a case from left to right, then the figures the client asked for. */
function Figures({ metrics: m }: { metrics: Metrics }) {
  const t = m.totals;
  const path = [
    ["Received", t.cases, "NDR cases"],
    ["Contacted", t.contacted, `${percent(t.cases ? pct(t.contacted, t.cases) : null)} of cases`],
    ["Replied", t.customer_replied, `${percent(m.rates.replied_pct_of_contacted)} of contacted`],
    ["Resolved", t.resolved, "Closed with an outcome"],
    ["Rescued", t.rescued, `${percent(m.rates.rescued_pct_of_replied)} of those who replied`],
  ] as const;
  const now = [
    ["Waiting for the customer", number(t.pending_conversations)],
    ["Returning to the brand", number(t.rto_confirmed)],
    ["Opted out", number(t.opted_out)],
    ["Operator in control", number(t.human_takeovers)],
    ["Median time to resolve", minutes(m.timings_min.median_contact_to_resolution)],
    [
      "Cost per rescue",
      m.cost.per_rescue_inr === null ? "No data yet" : `${rupees(m.cost.per_rescue_inr)} (est.)`,
    ],
  ];
  return (
    <section aria-label="Key figures" className="rounded-lg border border-border bg-card">
      <ol className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5">
        {path.map(([name, value, note], index) => (
          <li
            key={name}
            className={cn(
              "border-border px-5 py-4 max-lg:border-b lg:border-r lg:last:border-r-0",
              index === path.length - 1 && "bg-accent-soft max-sm:col-span-2 lg:rounded-tr-lg",
            )}
          >
            <p className="text-sm text-muted-foreground">{name}</p>
            <p className="figures mt-1 text-[1.75rem] leading-9 font-semibold tracking-tight">
              {number(value)}
            </p>
            <p className="text-sm text-muted-foreground">{note}</p>
          </li>
        ))}
      </ol>
      <dl className="grid grid-cols-2 gap-x-6 gap-y-3 px-5 py-4 text-sm sm:grid-cols-3 lg:border-t lg:border-border xl:grid-cols-6">
        {now.map(([name, value]) => (
          <div key={name}>
            <dt className="text-muted-foreground">{name}</dt>
            <dd className="figures mt-0.5 font-medium">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
const pct = (part: number, whole: number) => Math.round((1000 * part) / whole) / 10;

function DeskQueue({ rows, total }: { rows?: CaseRow[]; total: number }) {
  return (
    <Panel
      title="Needs the desk"
      note={total ? `${number(total)} waiting for a person` : undefined}
      action={
        total ? (
          <Link
            href="/conversations?view=desk"
            className="text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            Open queue
          </Link>
        ) : null
      }
    >
      {!rows?.length ? (
        <p className="flex items-center gap-2 text-sm text-muted-foreground">
          <CircleCheckBig aria-hidden className="size-4 text-good" />
          Nobody is waiting. Cases the agent cannot settle appear here.
        </p>
      ) : (
        <ul className="-mx-5 -mb-5 divide-y divide-border border-t border-border">
          {rows.map((row) => (
            <li key={row.id}>
              <Link
                href={`/conversations?view=desk&case=${row.id}`}
                className="grid gap-x-4 px-5 py-2.5 text-sm hover:bg-muted/60 sm:grid-cols-[minmax(0,11rem)_minmax(0,1fr)_auto]"
              >
                <span className="font-medium">
                  {row.customer}
                  <span className="font-normal text-muted-foreground">, {row.brand}</span>
                </span>
                <span className="truncate text-critical">{escalation(row.escalation_reason)}</span>
                <span className="figures text-muted-foreground">
                  {ago(row.conversation?.last_message_at ?? row.attempted_at)}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Recent({ rows }: { rows?: Activity[] }) {
  return (
    <Panel title="Latest activity">
      {!rows ? (
        <p className="text-sm text-muted-foreground">Loading</p>
      ) : !rows.length ? (
        <Empty title="Nothing has happened yet">Replies and TMS updates appear here.</Empty>
      ) : (
        <ul className="space-y-3 text-sm">
          {rows.map((row) => {
            const detail = eventDetail(row.type, row.detail);
            return (
              <li key={row.id}>
                <Link
                  href={`/conversations?case=${row.case_id}`}
                  className="group grid grid-cols-[minmax(0,1fr)_auto] gap-x-3"
                >
                  <span className="font-medium underline-offset-4 group-hover:underline">
                    {eventName(row.type)}
                  </span>
                  <span className="figures text-muted-foreground">{ago(row.at)}</span>
                  <span className="col-span-2 truncate text-muted-foreground">
                    <span className="font-mono text-[0.8125rem]">{row.awb}</span>
                    {detail ? `, ${detail}` : `, ${row.brand}`}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}
