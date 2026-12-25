"use client";

import { useState } from "react";

import { BarList } from "@/components/desk/bar-list";
import { Stat } from "@/components/desk/overview";
import { FIELD, Notice, Panel, Problem } from "@/components/desk/states";
import { Skeleton } from "@/components/ui/skeleton";
import { usePoll } from "@/hooks/use-poll";
import { ACTIONS, label, LANGUAGES, minutes, number, percent, REASONS, rupees } from "@/lib/format";
import { fetchMetrics, type Source } from "@/services/desk";
import type { Group } from "@/types/desk";

const CLOSED: Record<string, string> = {
  ...ACTIONS,
  closed_politely: "Closed politely",
  opted_out: "Opted out",
};
const counts = (map: Record<string, number>, names: Record<string, string>) =>
  Object.entries(map)
    .sort((a, b) => b[1] - a[1])
    .map(([key, value]) => ({ name: label(names, key), value }));

export function Analytics() {
  const [source, setSource] = useState<Source>("pilot");
  const { data: m, error, refresh } = usePoll(source, () => fetchMetrics(source), 20000);
  if (error && !m) return <Problem error={error} retry={refresh} />;
  return (
    <div className="space-y-5">
      <select
        aria-label="Data source"
        className={FIELD}
        value={source}
        onChange={(e) => setSource(e.target.value as Source)}
      >
        <option value="pilot">Pilot cases</option>
        <option value="eval">Evaluation runs</option>
      </select>
      {!m ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <>
          <dl className="grid gap-px overflow-hidden rounded-md border border-border bg-border sm:grid-cols-2 xl:grid-cols-3">
            <Stat
              name="Return rate so far"
              value={percent(m.rates.rto_pct_of_cases)}
              note={`Returns booked, of all cases. Baseline ${m.targets.baseline_rto_pct}%, target below ${m.targets.target_rto_pct}%`}
            />
            <Stat
              name="Rescued, of customers contacted"
              value={percent(m.rates.rescued_pct_of_contacted)}
              note={`${number(m.totals.rescued)} of ${number(m.totals.contacted)}`}
            />
            <Stat
              name="Re-attempt success"
              value="Not measurable"
              note={`The TMS does not report final delivery. Target above ${m.targets.target_reattempt_success_pct}%`}
            />
            <Stat
              name="Contacted within 30 min of the failed attempt"
              value={percent(m.rates.contacted_within_30_min_of_attempt_pct)}
              note={`Median ${minutes(m.timings_min.median_attempt_to_contact)}. Includes any backlog older than the pilot`}
            />
            <Stat
              name="Contacted within 30 min of ingest"
              value={percent(m.rates.contacted_within_30_min_of_ingest_pct)}
              note={`Median ${minutes(m.timings_min.median_ingest_to_contact)}`}
            />
            <Stat
              name="Median time to resolve"
              value={minutes(m.timings_min.median_contact_to_resolution)}
              note="From first message to a TMS-confirmed outcome"
            />
          </dl>
          <div className="grid gap-5 xl:grid-cols-3">
            <Panel title="Outcomes">
              {Object.keys(m.by_resolution).length ? (
                <BarList unit="cases" rows={counts(m.by_resolution, CLOSED)} />
              ) : (
                <Notice>No case has closed yet.</Notice>
              )}
            </Panel>
            <Panel title="Conversation language">
              {Object.keys(m.by_language).length ? (
                <BarList unit="conversations" rows={counts(m.by_language, LANGUAGES)} />
              ) : (
                <Notice>No conversations yet.</Notice>
              )}
            </Panel>
            <Panel title="Cost" note="Estimate: list prices for model tokens, converted to rupees">
              <dl className="space-y-2 text-sm">
                {[
                  [
                    "Per rescue",
                    m.cost.per_rescue_inr === null ? "No data yet" : rupees(m.cost.per_rescue_inr),
                  ],
                  ["Total", rupees(m.cost.total_inr)],
                  ["Model calls", number(m.cost.llm_calls)],
                  [
                    "Tokens in and out",
                    `${number(m.cost.prompt_tokens)} and ${number(m.cost.output_tokens)}`,
                  ],
                  ["Messages sent", number(m.cost.outbound_messages)],
                  ["Channel fee per message", rupees(m.cost.message_cost_inr)],
                ].map(([name, value]) => (
                  <div key={name} className="flex justify-between gap-4">
                    <dt className="text-muted-foreground">{name}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
            </Panel>
          </div>
          <div className="grid gap-5 xl:grid-cols-2">
            <Breakdown title="By failure reason" rows={m.by_reason} names={REASONS} />
            <Breakdown title="By brand" rows={m.by_brand} names={{}} />
          </div>
        </>
      )}
    </div>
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
      <table className="w-full text-sm">
        <thead className="text-muted-foreground">
          <tr className="text-right">
            <th scope="col" className="pb-2 text-left font-medium">
              Group
            </th>
            <th scope="col" className="pb-2 font-medium">
              Cases
            </th>
            <th scope="col" className="pb-2 font-medium">
              Rescued
            </th>
            <th scope="col" className="pb-2 font-medium">
              Returning
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map((row) => (
            <tr key={row.key} className="text-right tabular-nums">
              <th scope="row" className="py-2 text-left font-normal">
                {names[row.key] ?? row.key}
              </th>
              <td>{number(row.cases)}</td>
              <td>{number(row.rescued)}</td>
              <td>{number(row.rto)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}
