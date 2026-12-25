"use client";

import {
  ChevronLeft,
  ChevronRight,
  PackageSearch,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { CaseSheet } from "@/components/desk/case-sheet";
import { Empty, FIELD, Loading, Problem, Stale } from "@/components/desk/states";
import { StatusChip } from "@/components/desk/status-chip";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Segmented } from "@/components/ui/segmented";
import { usePoll } from "@/hooks/use-poll";
import { ACTIONS, ago, label, LANGUAGES, number, REASONS, STATUSES, when } from "@/lib/format";
import { cn } from "@/lib/utils";
import { caseQuery, fetchBrands, fetchCases, type CaseFilters } from "@/services/desk";
import type { CaseRow } from "@/types/desk";

const KEYS = [
  "source",
  "status",
  "reason",
  "language",
  "brand",
  "date_from",
  "date_to",
  "q",
  "page",
] as const;
type Key = (typeof KEYS)[number];

export function CasesTable() {
  const params = useSearchParams();
  const router = useRouter();
  const filters = Object.fromEntries(
    KEYS.map((key) => [key, params.get(key) ?? ""]),
  ) as CaseFilters;
  const query = caseQuery({ ...filters, source: filters.source || "pilot" });
  const { data, error, refresh } = usePoll(
    query,
    () => fetchCases({ ...filters, source: filters.source || "pilot" }),
    15000,
  );
  const brands = usePoll("brands", fetchBrands, 300000);
  const [open, setOpen] = useState<CaseRow | null>(null);
  const [more, setMore] = useState(false);

  // Filters live in the page address, so a filtered list can be shared and survives a reload.
  const set = (changes: Partial<Record<Key, string>>) => {
    const next = caseQuery({ ...filters, page: "", ...changes });
    router.replace(next ? `/cases?${next}` : "/cases", { scroll: false });
  };
  const page = Number(filters.page || 1);
  const pages = data ? Math.max(1, Math.ceil(data.total / data.per_page)) : 1;
  const active = KEYS.filter((key) => !["source", "page"].includes(key) && filters[key]);

  const select = (key: Key, all: string, options: [string, string][]) => (
    <select
      aria-label={all}
      className={`${FIELD} max-w-full`}
      value={filters[key] ?? ""}
      onChange={(event) => set({ [key]: event.target.value })}
    >
      <option value="">{all}</option>
      {options.map(([value, name]) => (
        <option key={value} value={value}>
          {name}
        </option>
      ))}
    </select>
  );

  return (
    <>
      <PageHeader
        title="NDR cases"
        description={data ? `${number(data.total)} ${active.length ? "match" : "in total"}` : " "}
      >
        <Segmented
          label="Data source"
          value={filters.source === "eval" ? "eval" : "pilot"}
          onChange={(value) => set({ source: value === "eval" ? "eval" : "" })}
          options={[
            { value: "pilot", name: "Pilot" },
            { value: "eval", name: "Evaluation runs" },
          ]}
        />
      </PageHeader>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <SearchBox key={filters.q || "none"} value={filters.q ?? ""} onSearch={(q) => set({ q })} />
        <Button
          variant="outline"
          size="lg"
          className="sm:hidden"
          aria-expanded={more}
          onClick={() => setMore(!more)}
        >
          <SlidersHorizontal aria-hidden />
          Filters{active.length ? ` (${active.length})` : ""}
        </Button>
        <div className={cn("flex flex-wrap items-center gap-2", !more && "max-sm:hidden")}>
          {select("status", "All statuses", Object.entries(STATUSES))}
          {select("reason", "All reasons", Object.entries(REASONS))}
          {select("language", "All languages", Object.entries(LANGUAGES))}
          {select(
            "brand",
            "All brands",
            (brands.data ?? []).map((row) => [row.brand, row.brand]),
          )}
          <fieldset className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <legend className="sr-only">Date of the failed attempt</legend>
            <label className="flex items-center gap-2">
              Failed from
              <input
                type="date"
                className={`${FIELD} text-foreground`}
                value={filters.date_from ?? ""}
                onChange={(event) => set({ date_from: event.target.value })}
              />
            </label>
            <label className="flex items-center gap-2">
              to
              <input
                type="date"
                className={`${FIELD} text-foreground`}
                value={filters.date_to ?? ""}
                onChange={(event) => set({ date_to: event.target.value })}
              />
            </label>
          </fieldset>
        </div>
        {active.length ? (
          <Button
            variant="ghost"
            size="lg"
            onClick={() => router.replace(filters.source ? "/cases?source=eval" : "/cases")}
          >
            <X aria-hidden /> Clear filters
          </Button>
        ) : null}
      </div>

      {error && !data ? (
        <Problem error={error} retry={refresh} />
      ) : !data ? (
        <Loading rows={8} />
      ) : (
        <>
          {error ? <Stale /> : null}
          <div className="overflow-hidden rounded-lg border border-border bg-card">
            {data.data.length === 0 ? (
              <Empty icon={PackageSearch} title="No cases match">
                Remove a filter or search for another AWB.
              </Empty>
            ) : (
              <>
                <Table rows={data.data} onOpen={setOpen} />
                <Cards rows={data.data} onOpen={setOpen} />
              </>
            )}
          </div>
          <nav
            aria-label="Pages"
            className="figures mt-3 flex items-center justify-between gap-3 text-sm text-muted-foreground"
          >
            <p>
              Page {number(page)} of {number(pages)}
            </p>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="lg"
                disabled={page <= 1}
                onClick={() => set({ page: String(page - 1) })}
              >
                <ChevronLeft aria-hidden /> Previous
              </Button>
              <Button
                variant="outline"
                size="lg"
                disabled={page >= pages}
                onClick={() => set({ page: String(page + 1) })}
              >
                Next <ChevronRight aria-hidden />
              </Button>
            </div>
          </nav>
        </>
      )}
      <CaseSheet row={open} onClose={() => setOpen(null)} />
    </>
  );
}

function SearchBox({ value, onSearch }: { value: string; onSearch: (q: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => {
    if (text.trim() === value) return;
    const timer = setTimeout(() => onSearch(text.trim()), 400);
    return () => clearTimeout(timer);
  });
  return (
    <div className="relative min-w-0 flex-1 sm:w-64 sm:flex-none">
      <Search
        aria-hidden
        className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
      />
      <input
        type="search"
        aria-label="Search by AWB or NDR ID"
        placeholder="AWB or NDR ID"
        className={`${FIELD} w-full pl-8`}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
    </div>
  );
}

const lastSeen = (row: CaseRow) =>
  row.conversation ? ago(row.conversation.last_message_at) : "Not contacted";

type ListProps = { rows: CaseRow[]; onOpen: (row: CaseRow) => void };

function Table({ rows, onOpen }: ListProps) {
  return (
    <div className="hidden overflow-x-auto md:block">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-border bg-background text-muted-foreground">
          <tr>
            {["AWB", "Customer", "Failure reason", "Status", "Outcome"].map((name) => (
              <th key={name} scope="col" className="px-4 py-2.5 font-medium whitespace-nowrap">
                {name}
              </th>
            ))}
            {["Language", "Failed at", "Last activity"].map((name) => (
              <th
                key={name}
                scope="col"
                className="hidden px-4 py-2.5 font-medium whitespace-nowrap xl:table-cell"
              >
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map((row) => (
            <tr key={row.id} className="relative hover:bg-muted/50">
              <td className="px-4 py-2.5">
                {/* The button covers the row, so the whole row opens the case. */}
                <button
                  type="button"
                  onClick={() => onOpen(row)}
                  className="rounded-sm font-mono text-primary outline-none after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-ring focus-visible:after:ring-inset"
                >
                  {row.awb}
                </button>
                <span className="block text-muted-foreground">{row.brand}</span>
              </td>
              <td className="px-4 py-2.5">
                {row.customer}
                <span className="figures block whitespace-nowrap text-muted-foreground">
                  {row.phone}, {row.city}
                </span>
              </td>
              <td className="px-4 py-2.5">{label(REASONS, row.reason)}</td>
              <td className="px-4 py-2.5">
                <StatusChip status={row.status} />
              </td>
              <td className="px-4 py-2.5">
                {label({ ...ACTIONS, opted_out: "Opted out" }, row.resolution) || (
                  <span className="text-muted-foreground">Open</span>
                )}
              </td>
              <td className="hidden px-4 py-2.5 xl:table-cell">
                {label(LANGUAGES, row.conversation?.language)}
              </td>
              <td className="hidden px-4 py-2.5 whitespace-nowrap xl:table-cell">
                {when(row.attempted_at)}
              </td>
              <td className="hidden px-4 py-2.5 whitespace-nowrap xl:table-cell">
                {lastSeen(row)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** The same rows as a list for phones, where eight columns do not fit. */
function Cards({ rows, onOpen }: ListProps) {
  return (
    <ul className="divide-y divide-border md:hidden">
      {rows.map((row) => (
        <li key={row.id}>
          <button
            type="button"
            onClick={() => onOpen(row)}
            className="w-full px-4 py-3 text-left text-sm outline-none hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
          >
            <span className="flex items-start justify-between gap-3">
              <span className="min-w-0">
                <span className="block font-medium">{row.customer}</span>
                <span className="block font-mono text-[0.8125rem] text-muted-foreground">
                  {row.awb}
                </span>
              </span>
              <StatusChip status={row.status} />
            </span>
            <span className="mt-2 block text-muted-foreground">
              {row.brand}, {label(REASONS, row.reason).toLowerCase()}, {lastSeen(row)}
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
