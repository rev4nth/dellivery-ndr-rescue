"use client";

import Link from "next/link";
import { useState } from "react";

import { CaseFacts } from "@/components/desk/case-facts";
import { Loading, Problem } from "@/components/desk/states";
import { StatusChip } from "@/components/desk/status-chip";
import { Timeline } from "@/components/desk/timeline";
import { buttonVariants } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { Segmented } from "@/components/ui/segmented";
import { usePoll } from "@/hooks/use-poll";
import { fetchCase } from "@/services/desk";
import type { CaseRow } from "@/types/desk";

/** A look at one case without leaving the list. */
export function CaseSheet({ row, onClose }: { row: CaseRow | null; onClose: () => void }) {
  return (
    <Modal
      open={Boolean(row)}
      onOpenChange={(open) => (open ? null : onClose())}
      side="right"
      title={row ? `${row.customer}, ${row.brand}` : ""}
      description={
        row ? (
          <span className="flex flex-wrap items-center gap-2">
            <StatusChip status={row.status} />
            <span className="font-mono">{row.awb}</span>
          </span>
        ) : null
      }
      footer={
        row ? (
          <Link
            href={`/conversations?case=${row.id}`}
            className={buttonVariants({ size: "lg", className: "px-4" })}
          >
            Open conversation
          </Link>
        ) : null
      }
    >
      {row ? <Body id={row.id} /> : null}
    </Modal>
  );
}

function Body({ id }: { id: string }) {
  const { data, error, refresh } = usePoll(id, () => fetchCase(id), 10000);
  const [view, setView] = useState<"details" | "timeline">("details");
  return (
    <div className="p-5">
      <Segmented
        label="Case view"
        className="mb-5"
        value={view}
        onChange={setView}
        options={[
          { value: "details", name: "Details" },
          { value: "timeline", name: "Timeline" },
        ]}
      />
      {error && !data ? (
        <Problem error={error} retry={refresh} />
      ) : !data ? (
        <Loading rows={4} />
      ) : view === "details" ? (
        <CaseFacts detail={data} />
      ) : (
        <Timeline events={data.timeline} />
      )}
    </div>
  );
}
