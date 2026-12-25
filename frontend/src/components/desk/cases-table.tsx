"use client";

import Link from "next/link";
import { useState } from "react";

import { FIELD, Notice, Problem } from "@/components/desk/states";
import { StatusChip } from "@/components/desk/status-chip";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { usePoll } from "@/hooks/use-poll";
import { ACTIONS, ago, label, LANGUAGES, number, REASONS, STATUSES, when } from "@/lib/format";
import { caseQuery, fetchCases, type CaseFilters } from "@/services/desk";

const BRANDS = [
  "Bewakoof",
  "boAt",
  "Bombay Shaving Co",
  "Lenskart Lite",
  "Mamaearth",
  "Plum",
  "Snitch",
  "Sugar Cosmetics",
  "The Souled Store",
  "Wakefit",
];
const EMPTY: CaseFilters = { source: "pilot", page: "1" };

export function CasesTable() {
  const [filters, setFilters] = useState<CaseFilters>(EMPTY);
  const { data, error, refresh } = usePoll(caseQuery(filters), () => fetchCases(filters), 15000);
  const set = (key: keyof CaseFilters, value: string) =>
    setFilters((old) => ({ ...old, [key]: value, page: "1" }));
  const page = Number(filters.page ?? 1);
  const pages = data ? Math.max(1, Math.ceil(data.total / data.per_page)) : 1;

  const select = (key: keyof CaseFilters, all: string, options: Record<string, string>) => (
    <select
      aria-label={all}
      className={FIELD}
      value={filters[key] ?? ""}
      onChange={(e) => set(key, e.target.value)}
    >
      <option value="">{all}</option>
      {Object.entries(options).map(([value, name]) => (
        <option key={value} value={value}>
          {name}
        </option>
      ))}
    </select>
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="search"
          aria-label="Search by AWB or NDR ID"
          placeholder="Search AWB or NDR ID"
          className={`${FIELD} w-56`}
          value={filters.q ?? ""}
          onChange={(e) => set("q", e.target.value)}
        />
        {select("reason", "All reasons", REASONS)}
        {select("status", "All statuses", STATUSES)}
        {select("language", "All languages", LANGUAGES)}
        {select("brand", "All brands", Object.fromEntries(BRANDS.map((b) => [b, b])))}
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          Failed from
          <input
            type="date"
            className={FIELD}
            value={filters.date_from ?? ""}
            onChange={(e) => set("date_from", e.target.value)}
          />
        </label>
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          to
          <input
            type="date"
            className={FIELD}
            value={filters.date_to ?? ""}
            onChange={(e) => set("date_to", e.target.value)}
          />
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={filters.escalated === "true"}
            onChange={(e) => set("escalated", e.target.checked ? "true" : "")}
          />
          Needs the desk
        </label>
        <select
          aria-label="Data source"
          className={FIELD}
          value={filters.source}
          onChange={(e) => set("source", e.target.value)}
        >
          <option value="pilot">Pilot cases</option>
          <option value="eval">Evaluation runs</option>
        </select>
        <Button variant="ghost" size="lg" onClick={() => setFilters(EMPTY)}>
          Clear
        </Button>
      </div>

      {error && !data ? (
        <Problem error={error} retry={refresh} />
      ) : !data ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <>
          <div className="overflow-x-auto rounded-md border border-border bg-card">
            <table className="w-full min-w-[960px] text-left text-sm">
              <thead className="border-b border-border text-muted-foreground">
                <tr>
                  {[
                    "AWB",
                    "Customer",
                    "Failure reason",
                    "Status",
                    "Outcome",
                    "Language",
                    "Failed at",
                    "Last activity",
                  ].map((name) => (
                    <th
                      key={name}
                      scope="col"
                      className="px-4 py-2.5 font-medium whitespace-nowrap"
                    >
                      {name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {data.data.map((row) => (
                  <tr key={row.id} className="hover:bg-muted/60">
                    <td className="px-4 py-2.5">
                      <Link
                        href={`/conversations?case=${row.id}`}
                        className="font-mono text-primary underline-offset-4 hover:underline"
                      >
                        {row.awb}
                      </Link>
                      <span className="block text-muted-foreground">{row.brand}</span>
                    </td>
                    <td className="px-4 py-2.5">
                      {row.customer}
                      <span className="block text-muted-foreground">
                        {row.phone}, {row.city}
                      </span>
                    </td>
                    <td className="px-4 py-2.5">{label(REASONS, row.reason)}</td>
                    <td className="px-4 py-2.5">
                      <StatusChip status={row.status} />
                    </td>
                    <td className="px-4 py-2.5">{label(ACTIONS, row.resolution) || "Open"}</td>
                    <td className="px-4 py-2.5">{label(LANGUAGES, row.conversation?.language)}</td>
                    <td className="px-4 py-2.5 whitespace-nowrap">{when(row.attempted_at)}</td>
                    <td className="px-4 py-2.5 whitespace-nowrap">
                      {row.conversation ? ago(row.conversation.last_message_at) : "Not contacted"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {data.data.length === 0 ? <Notice>No cases match these filters.</Notice> : null}
          </div>
          <div className="flex items-center justify-between text-sm text-muted-foreground">
            <p>{number(data.total)} cases</p>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                disabled={page <= 1}
                onClick={() => setFilters({ ...filters, page: String(page - 1) })}
              >
                Previous
              </Button>
              Page {page} of {pages}
              <Button
                variant="outline"
                disabled={page >= pages}
                onClick={() => setFilters({ ...filters, page: String(page + 1) })}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
