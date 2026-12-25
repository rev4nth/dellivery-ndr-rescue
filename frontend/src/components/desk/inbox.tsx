"use client";

import { Inbox as InboxIcon, Search, UserRound } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useDeferredValue, useState } from "react";

import { CaseWorkspace } from "@/components/desk/case-workspace";
import { Empty, FIELD, Loading, Problem } from "@/components/desk/states";
import { StatusChip } from "@/components/desk/status-chip";
import { usePoll } from "@/hooks/use-poll";
import { ago, escalation, label, LANGUAGES, number } from "@/lib/format";
import { cn } from "@/lib/utils";
import { caseQuery, fetchCases, type CaseFilters } from "@/services/desk";
import type { CaseRow } from "@/types/desk";

const VIEWS: Record<string, { name: string; filters: CaseFilters; empty: string }> = {
  replied: {
    name: "Customer replied",
    filters: { replied: "true" },
    empty: "Conversations appear here when a customer answers.",
  },
  desk: {
    name: "Needs the desk",
    filters: { escalated: "true" },
    empty: "Nobody is waiting for a person.",
  },
  all: { name: "All conversations", filters: {}, empty: "No customer has been contacted yet." },
  eval: {
    name: "Evaluation runs",
    filters: { source: "eval" },
    empty: "Conversations started by the evaluation API appear here.",
  },
};

export function Inbox() {
  const params = useSearchParams();
  const router = useRouter();
  const chosen = params.get("case");
  const view = VIEWS[params.get("view") ?? ""] ? (params.get("view") as string) : "replied";
  const [search, setSearch] = useState("");
  const q = useDeferredValue(search.trim());
  const filters = { ...VIEWS[view].filters, ...(q ? { q } : {}) };
  const { data, error, refresh } = usePoll(
    `${view}?${caseQuery(filters)}`,
    () => fetchCases(filters),
    6000,
  );
  // On a wide screen the first conversation opens by itself; on a phone the list comes first.
  const selected = chosen ?? data?.data[0]?.id;

  return (
    <div className="-m-4 grid h-[calc(100dvh-3.5rem)] grid-cols-[minmax(0,1fr)] bg-card lg:-m-6 lg:grid-cols-[19rem_minmax(0,1fr)]">
      <h1 className="sr-only">Conversations</h1>
      <section
        aria-label="Conversation list"
        className={cn(
          "min-h-0 flex-col border-r border-border",
          chosen ? "hidden lg:flex" : "flex",
        )}
      >
        <div className="space-y-2 border-b border-border p-3">
          <select
            aria-label="Show"
            className={`${FIELD} w-full font-medium`}
            value={view}
            onChange={(event) => router.replace(`/conversations?view=${event.target.value}`)}
          >
            {Object.entries(VIEWS).map(([key, item]) => (
              <option key={key} value={key}>
                {item.name}
              </option>
            ))}
          </select>
          <div className="relative">
            <Search
              aria-hidden
              className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
            />
            <input
              type="search"
              aria-label="Find a conversation by AWB"
              placeholder="Find by AWB"
              className={`${FIELD} w-full pl-8`}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">
          {error && !data ? (
            <div className="p-3">
              <Problem error={error} retry={refresh} />
            </div>
          ) : !data ? (
            <div className="p-3">
              <Loading rows={5} />
            </div>
          ) : data.data.length === 0 ? (
            <Empty icon={InboxIcon} title={q ? "No match" : "Nothing here"}>
              {q ? "Check the AWB, or look in all conversations." : VIEWS[view].empty}
            </Empty>
          ) : (
            <ul className="divide-y divide-border">
              {data.data.map((row) => (
                <Item key={row.id} row={row} view={view} selected={row.id === selected} />
              ))}
            </ul>
          )}
        </div>
        {data ? (
          <p className="figures border-t border-border px-4 py-2 text-sm text-muted-foreground">
            {number(data.total)} in this view
            {data.total > data.data.length ? `, latest ${data.data.length} shown` : ""}
          </p>
        ) : null}
      </section>
      <div className={cn("min-h-0", chosen ? "block" : "hidden lg:block")}>
        {selected ? (
          <CaseWorkspace key={selected} caseId={selected} back={`/conversations?view=${view}`} />
        ) : (
          <Empty icon={InboxIcon} title="Choose a conversation">
            The chat, shipment and timeline open here.
          </Empty>
        )}
      </div>
    </div>
  );
}

function Item({ row, view, selected }: { row: CaseRow; view: string; selected: boolean }) {
  return (
    <li>
      <Link
        href={`/conversations?view=${view}&case=${row.id}`}
        aria-current={selected ? "true" : undefined}
        className={cn(
          "block border-l-[3px] px-4 py-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
          selected ? "border-l-primary bg-accent-soft" : "border-l-transparent hover:bg-muted/60",
        )}
      >
        <span className="flex justify-between gap-2">
          <span className="truncate font-medium">{row.customer}</span>
          <span className="figures shrink-0 text-muted-foreground">
            {ago(row.conversation?.last_message_at ?? null)}
          </span>
        </span>
        <span className="block truncate text-muted-foreground">
          {row.brand}, {label(LANGUAGES, row.conversation?.language)}
        </span>
        <span className="mt-1.5 flex flex-wrap items-center gap-1.5">
          {row.conversation?.human_takeover ? (
            <span className="inline-flex h-6 items-center gap-1.5 rounded-md bg-primary px-2 text-primary-foreground">
              <UserRound aria-hidden className="size-3.5" /> With an operator
            </span>
          ) : (
            <StatusChip status={row.status} />
          )}
        </span>
        {row.status === "escalated" ? (
          <span className="mt-1 block truncate text-critical">
            {escalation(row.escalation_reason)}
          </span>
        ) : null}
      </Link>
    </li>
  );
}
