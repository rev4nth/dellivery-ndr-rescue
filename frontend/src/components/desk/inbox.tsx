"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { CaseWorkspace } from "@/components/desk/case-workspace";
import { FIELD, Notice, Problem } from "@/components/desk/states";
import { StatusChip } from "@/components/desk/status-chip";
import { Skeleton } from "@/components/ui/skeleton";
import { usePoll } from "@/hooks/use-poll";
import { ago, label, LANGUAGES } from "@/lib/format";
import { cn } from "@/lib/utils";
import { caseQuery, fetchCases, type CaseFilters } from "@/services/desk";

const VIEWS: Record<string, { name: string; filters: CaseFilters }> = {
  replied: { name: "Customer replied", filters: { replied: "true" } },
  desk: { name: "Needs the desk", filters: { escalated: "true" } },
  all: { name: "All conversations", filters: {} },
  eval: { name: "Evaluation runs", filters: { source: "eval" } },
};

export function Inbox() {
  const chosen = useSearchParams().get("case");
  const [view, setView] = useState("replied");
  const filters = VIEWS[view].filters;
  const { data, error, refresh } = usePoll(
    caseQuery(filters) + view,
    () => fetchCases(filters),
    6000,
  );
  const selected = chosen ?? data?.data[0]?.id;

  if (error && !data) return <Problem error={error} retry={refresh} />;
  return (
    <div className="grid gap-4 lg:h-[calc(100vh-10.5rem)] lg:grid-cols-[17rem_minmax(0,1fr)]">
      <section
        aria-label="Conversations"
        className="flex max-h-80 flex-col rounded-md border border-border bg-card lg:max-h-none lg:min-h-0"
      >
        <div className="border-b border-border p-2">
          <select
            aria-label="Show"
            className={`${FIELD} w-full`}
            value={view}
            onChange={(e) => setView(e.target.value)}
          >
            {Object.entries(VIEWS).map(([key, item]) => (
              <option key={key} value={key}>
                {item.name}
              </option>
            ))}
          </select>
        </div>
        {!data ? (
          <Skeleton className="m-2 h-40" />
        ) : data.data.length === 0 ? (
          <Notice>No conversations here yet.</Notice>
        ) : (
          <ul className="min-h-0 flex-1 divide-y divide-border overflow-y-auto">
            {data.data.map((row) => (
              <li key={row.id}>
                <Link
                  href={`/conversations?case=${row.id}`}
                  aria-current={row.id === selected}
                  className={cn(
                    "block px-3 py-2.5 hover:bg-muted",
                    row.id === selected && "bg-muted",
                  )}
                >
                  <span className="flex justify-between gap-2 text-sm">
                    <span className="font-medium">{row.customer}</span>
                    <span className="text-muted-foreground">
                      {ago(row.conversation?.last_message_at ?? null)}
                    </span>
                  </span>
                  <span className="block text-sm text-muted-foreground">
                    {row.brand}, {label(LANGUAGES, row.conversation?.language)}
                  </span>
                  <span className="mt-1 block">
                    <StatusChip status={row.status} />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
      {selected ? (
        <CaseWorkspace key={selected} caseId={selected} />
      ) : (
        <div className="rounded-md border border-border bg-card">
          <Notice>Choose a conversation to see the chat, shipment and timeline.</Notice>
        </div>
      )}
    </div>
  );
}
