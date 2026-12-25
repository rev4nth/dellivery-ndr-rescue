"use client";

import {
  Bot,
  CircleCheck,
  CircleHelp,
  CircleX,
  Inbox,
  MessageCircle,
  Phone,
  Send,
  StickyNote,
  TriangleAlert,
  UserRound,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";

import { Segmented } from "@/components/ui/segmented";
import { eventDetail, eventName, when } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { TimelineEvent } from "@/types/desk";

type Group = "customer" | "tms" | "people" | "agent";
const NEUTRAL = "text-muted-foreground";
const LOOK: Record<string, [LucideIcon, string, Group]> = {
  ndr_received: [Inbox, NEUTRAL, "tms"],
  outreach_sent: [Send, NEUTRAL, "customer"],
  outreach_skipped: [TriangleAlert, NEUTRAL, "customer"],
  reminder_sent: [Send, NEUTRAL, "customer"],
  customer_replied: [MessageCircle, "text-primary", "customer"],
  intent_detected: [Bot, NEUTRAL, "agent"],
  validation: [Bot, NEUTRAL, "agent"],
  ai_reply_suppressed: [Bot, NEUTRAL, "agent"],
  tms_action_requested: [Send, NEUTRAL, "tms"],
  tms_action_succeeded: [CircleCheck, "text-good", "tms"],
  tms_action_failed: [CircleX, "text-critical", "tms"],
  tms_action_unknown: [CircleHelp, "text-warning", "tms"],
  escalated: [TriangleAlert, "text-critical", "people"],
  takeover_started: [UserRound, "text-primary", "people"],
  takeover_ended: [UserRound, NEUTRAL, "people"],
  manual_message: [UserRound, "text-primary", "people"],
  operator_note: [StickyNote, "text-warning", "people"],
  case_closed: [CircleCheck, NEUTRAL, "tms"],
};
const look = (type: string) =>
  LOOK[type] ??
  (type.startsWith("call_")
    ? ([Phone, NEUTRAL, "customer"] as const)
    : ([Bot, NEUTRAL, "agent"] as const));

const VIEWS = [
  { value: "all", name: "All" },
  { value: "customer", name: "Customer" },
  { value: "tms", name: "TMS" },
  { value: "people", name: "Desk" },
] as const;

export function Timeline({ events }: { events: TimelineEvent[] }) {
  const [view, setView] = useState<(typeof VIEWS)[number]["value"]>("all");
  const shown = events.filter((event) => view === "all" || look(event.type)[2] === view);
  return (
    <div>
      <Segmented label="Show events" options={VIEWS} value={view} onChange={setView} />
      {shown.length ? (
        <ol className="mt-4">
          {shown.map((event, index) => {
            const [Icon, tone] = look(event.type);
            const detail = eventDetail(event.type, event.detail);
            return (
              <li key={event.id} className="relative flex gap-3 pb-4 text-sm last:pb-0">
                {index < shown.length - 1 ? (
                  <span
                    aria-hidden
                    className="absolute top-6 bottom-0 left-[0.6875rem] w-px bg-border"
                  />
                ) : null}
                <span
                  aria-hidden
                  className={cn("mt-0.5 grid size-[1.4375rem] shrink-0 place-items-center", tone)}
                >
                  <Icon className="size-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap justify-between gap-x-3">
                    <span className="font-medium">{eventName(event.type)}</span>
                    <time dateTime={event.at} className="figures text-muted-foreground">
                      {when(event.at)}
                    </time>
                  </div>
                  {detail ? <p className="break-words text-muted-foreground">{detail}</p> : null}
                </div>
              </li>
            );
          })}
        </ol>
      ) : (
        <p className="py-6 text-sm text-muted-foreground">No events of this kind yet.</p>
      )}
    </div>
  );
}
