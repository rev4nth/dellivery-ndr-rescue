import {
  CircleCheck,
  CircleDashed,
  CircleSlash,
  MessageCircle,
  TriangleAlert,
  Undo2,
} from "lucide-react";

import { label, STATUSES } from "@/lib/format";
import { cn } from "@/lib/utils";

const NEUTRAL = "bg-muted text-foreground";
const LOOK = {
  resolved: [CircleCheck, "bg-good-soft text-good"],
  escalated: [TriangleAlert, "bg-critical-soft text-critical"],
  rto_confirmed: [Undo2, NEUTRAL],
  opted_out: [CircleSlash, NEUTRAL],
  closed: [CircleSlash, NEUTRAL],
  in_conversation: [MessageCircle, "bg-accent-soft text-primary"],
} as const;

export function StatusChip({ status, className }: { status: string; className?: string }) {
  const [Icon, tone] = LOOK[status as keyof typeof LOOK] ?? [CircleDashed, NEUTRAL];
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center gap-1.5 rounded-md px-2 text-sm whitespace-nowrap",
        tone,
        className,
      )}
    >
      <Icon aria-hidden className="size-3.5" />
      {label(STATUSES, status)}
    </span>
  );
}
