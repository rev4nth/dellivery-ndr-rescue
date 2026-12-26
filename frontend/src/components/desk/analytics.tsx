"use client";

import { useState, type ReactNode } from "react";

import { BarList } from "@/components/desk/bar-list";
import { FIELD, Loading, Panel, Problem, Stale } from "@/components/desk/states";
import { Trend } from "@/components/desk/trend";
import { PageHeader } from "@/components/layout/page-header";
import { Segmented } from "@/components/ui/segmented";
import { usePoll } from "@/hooks/use-poll";
import {
  ACTIONS,
  indiaDay,
  label,
  LANGUAGES,
  minutes,
  number,
  percent,
  REASONS,
  rupees,
} from "@/lib/format";
import { fetchMetrics, type Source } from "@/services/desk";
import type { Group, Metrics } from "@/types/desk";

const CLOSED: Record<string, string> = {
  ...ACTIONS,
  closed_politely: "Closed politely",
  opted_out: "Opted out",
};
const RANGES = [
  { value: "all", name: "All time" },
  { value: "today", name: "Today" },
  { value: "week", name: "Last 7 days" },
  { value: "custom", name: "Custom" },
] as const;
type Range = (typeof RANGES)[number]["value"];

export function Analytics() {
  const [source, setSource] = useState<Source>("pilot");
  const [range, setRange] = useState<Range>("all");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const start = range === "today" ? indiaDay() : range === "week" ? indiaDay(-6) : from;
  const span: [string, string] =
    range === "all" ? ["", ""] : range === "custom" ? [from, to] : [start, ""];
  const {
    data: m,
    error,
    refresh,
  } = usePoll(`${source}|${span.join("|")}`, () => fetchMetrics(source, span[0], span[1]), 30000);

  return (
    <>
      <PageHeader title="Analytics" description="By the day a case reached us, in Indian time">
        <Segmented
          label="Data source"
          value={source}
          onChange={setSource}
          options={[
            { value: "pilot", name: "Pilot" },
            { value: "eval", name: "Evaluation runs" },
          ]}
        />
      </PageHeader>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <Segmented label="Period" options={RANGES} value={range} onChange={setRange} />
        {range === "custom" ? (
          <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <input
              type="date"
              aria-label="From"
              className={`${FIELD} text-foreground`}
              value={from}
              max={to || undefined}
              onChange={(event) => setFrom(event.target.value)}
            />
            to
            <input
              type="date"
              aria-label="To"
              className={`${FIELD} text-foreground`}
              value={to}
              min={from || undefined}
              onChange={(event) => setTo(event.target.value)}
            />
          </div>
        ) : null}
      </div>
      {error && !m ? (
        <Problem error={error} retry={refresh} />
      ) : !m ? (
        <Loading />
      ) : (
        <>
          {error ? <Stale /> : null}
          <Report m={m} />
        </>
      )}
    </>
  );
}

function Report({ m }: { m: Metrics }) {
  const { totals: t, rates: r, timings_min: time, targets, ai, cost } = m;
  return (
    <div className="space-y-5">
      <p className="rounded-lg border border-warning/30 bg-warning-soft px-4 py-2.5 text-sm text-warning">
        Sandbox data. The parcels are simulated and the replies come from test conversations, so
        these figures do not predict results with real customers.
      </p>
      <section aria-label="Client targets" className="rounded-lg border border-border bg-card">
        <table className="w-full text-left text-sm max-md:block">
          <caption className="px-5 pt-4 pb-2 text-left font-semibold max-md:block">
            Client targets
          </caption>
          {/* On a phone each row becomes a block, so nothing is hidden to the side. */}
          <thead className="text-muted-foreground max-md:sr-only">
            <tr className="border-b border-border">
              {["Measure", "Now", "Target", "How it is counted"].map((name) => (
                <th key={name} scope="col" className="px-5 py-2 font-medium">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border max-md:block">
            {(
              [
                [
                  "Return rate so far",
                  percent(r.rto_pct_of_cases),
                  `Below ${targets.target_rto_pct}%, from ${targets.baseline_rto_pct}%`,
                  "Returns confirmed by the TMS, of all cases. Open cases can still be returned.",
                ],
                [
                  "Re-attempt success",
                  "Not measurable",
                  `Above ${targets.target_reattempt_success_pct}%`,
                  "The TMS does not say whether the parcel was delivered in the end.",
                ],
                [
                  "Median time to resolve",
                  minutes(time.median_contact_to_resolution),
                  "Under 2 hours",
                  "First message to an outcome the TMS confirmed.",
                ],
                [
                  "Contacted in 30 minutes",
                  percent(r.contacted_within_30_min_of_attempt_pct),
                  "Every customer",
                  `Counted from the failed attempt. From the moment we received the case: ${percent(r.contacted_within_30_min_of_ingest_pct)}.`,
                ],
                [
                  "Cost per rescue",
                  cost.per_rescue_inr === null ? "No data yet" : rupees(cost.per_rescue_inr),
                  `Up to ${rupees(targets.cost_threshold_inr, 0)}`,
                  "Estimate: AI and message fees, divided by rescued cases. Hosting is not included.",
                ],
              ] as const
            ).map(([name, value, target, how]) => (
              <tr key={name} className="max-md:block max-md:px-5 max-md:py-3">
                <th scope="row" className="font-medium max-md:block md:px-5 md:py-2.5">
                  {name}
                </th>
                <td className="whitespace-nowrap max-md:mt-0.5 max-md:inline-block max-md:text-base max-md:font-medium md:px-5 md:py-2.5">
                  {value}
                </td>
                <td className="whitespace-nowrap text-muted-foreground max-md:ml-3 max-md:inline-block md:px-5 md:py-2.5">
                  <span className="md:hidden">Target: </span>
                  {target}
                </td>
                <td className="text-muted-foreground max-md:mt-0.5 max-md:block md:px-5 md:py-2.5">
                  {how}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Panel title="Activity over time">
          <Trend trend={m.trend} />
        </Panel>
        <Panel
          title="Outcomes"
          note={`${number(t.resolved)} of ${number(t.cases)} cases are closed`}
        >
          {t.resolved ? (
            <BarList
              unit="cases"
              rows={Object.entries(m.by_resolution)
                .sort((a, b) => b[1] - a[1])
                .map(([key, value]) => ({ name: label(CLOSED, key), value }))}
            />
          ) : (
            <Quiet>No case has closed in this period.</Quiet>
          )}
        </Panel>
      </div>

      <div className="grid gap-5 lg:grid-cols-2 xl:grid-cols-3">
        <Reading ai={ai} />
        <Writes m={m} />
        <Cost m={m} />
      </div>
      <div className="grid gap-5 xl:grid-cols-3">
        <Breakdown title="By language" rows={m.by_language_performance} names={LANGUAGES} />
        <Breakdown title="By failure reason" rows={m.by_reason} names={REASONS} />
        <Breakdown title="By brand" rows={m.by_brand} names={{}} />
      </div>
    </div>
  );
}

const Quiet = ({ children }: { children: ReactNode }) => (
  <p className="text-sm text-muted-foreground">{children}</p>
);

function Pairs({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="space-y-2 text-sm">
      {rows.map(([name, value]) => (
        <div key={name} className="flex justify-between gap-4">
          <dt className="text-muted-foreground">{name}</dt>
          <dd className="figures text-right">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Reading({ ai }: { ai: Metrics["ai"] }) {
  const errors = Object.entries(ai.errors)
    .map(([code, count]) => `${code.replace("_", " ")} (${count})`)
    .join(", ");
  return (
    <Panel title="Reading messages" note="The AI model is asked only when the rules are not certain">
      {ai.messages_read ? (
        <Pairs
          rows={[
            ["Messages read", number(ai.messages_read)],
            ["Clear to the rules", number(ai.read_by_rules)],
            ["Read by the AI model", number(ai.read_by_model)],
            [
              "No AI model answered",
              `${number(ai.fallback_to_rules)}${ai.fallback_pct === null ? "" : ` (${ai.fallback_pct}%)`}`,
            ],
            [
              "AI response time",
              ai.median_latency_ms === null
                ? "No data yet"
                : `${(ai.median_latency_ms / 1000).toFixed(1)} s median`,
            ],
            ["Failed calls", errors || "None"],
          ]}
        />
      ) : (
        <Quiet>No customer has replied in this period.</Quiet>
      )}
    </Panel>
  );
}

function Writes({ m }: { m: Metrics }) {
  const rows = Object.entries(m.writes_by_action);
  return (
    <Panel
      title="TMS updates"
      note={
        rows.length ? `${percent(m.rates.tms_write_success_pct)} confirmed by reading back` : null
      }
    >
      {rows.length ? (
        <table className="w-full text-sm max-sm:text-[0.8125rem]">
          <thead className="text-muted-foreground">
            <tr className="text-right">
              <th scope="col" className="pb-1.5 text-left font-medium">
                Action
              </th>
              <th scope="col" className="pb-1.5 font-medium">
                Confirmed
              </th>
              <th scope="col" className="pb-1.5 font-medium">
                Not confirmed
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([action, counts]) => (
              <tr key={action} className="text-right">
                <th scope="row" className="py-1 text-left font-normal">
                  {label(ACTIONS, action)}
                </th>
                <td>{number(counts.succeeded ?? 0)}</td>
                <td>{number((counts.failed ?? 0) + (counts.unknown ?? 0))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <Quiet>Nothing was written to the TMS in this period.</Quiet>
      )}
    </Panel>
  );
}

function Cost({ m: { cost } }: { m: Metrics }) {
  return (
    <Panel title="Cost" note="Estimated from use and list prices, not from bills">
      <Pairs
        rows={[
          ["AI", rupees(cost.ai_inr)],
          [
            "Messages",
            cost.message_cost_inr
              ? rupees(cost.messaging_inr)
              : `${rupees(0)}, web chat has no fee`,
          ],
          [
            "Total by use",
            <strong key="total" className="font-semibold">
              {rupees(cost.total_inr)}
            </strong>,
          ],
          [
            "Hosting per month",
            cost.infra_monthly_inr === null ? "Not entered" : rupees(cost.infra_monthly_inr, 0),
          ],
          ["AI calls", number(cost.llm_calls)],
          ["Tokens in and out", `${number(cost.prompt_tokens)} and ${number(cost.output_tokens)}`],
        ]}
      />
    </Panel>
  );
}

function Breakdown({
  title,
  rows,
  names,
}: {
  title: string;
  rows: Group[];
  names: Record<string, string>;
}) {
  return (
    <Panel title={title}>
      {rows.length ? (
        <table className="w-full text-sm max-sm:text-[0.8125rem]">
          <thead className="text-muted-foreground">
            <tr className="text-right">
              <th scope="col" className="pb-1.5 text-left font-medium">
                <span className="sr-only">Group</span>
              </th>
              {["Cases", "Replied", "Rescued", "Returned"].map((name) => (
                <th key={name} scope="col" className="pb-1.5 pl-2 font-medium sm:pl-3">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key} className="text-right">
                <th scope="row" className="py-1 text-left font-normal">
                  {names[row.key] ?? row.key}
                </th>
                <td>{number(row.cases)}</td>
                <td>{number(row.replied)}</td>
                <td>{number(row.rescued)}</td>
                <td>{number(row.rto)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <Quiet>No cases in this period.</Quiet>
      )}
    </Panel>
  );
}
