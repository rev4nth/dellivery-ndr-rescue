import {
  CircleCheck,
  CircleDashed,
  CircleSlash,
  MessageCircle,
  TriangleAlert,
  Undo2,
} from "lucide-react";

import { label, STATUSES } from "@/lib/format";

const LOOK = {
  resolved: [CircleCheck, "text-good"],
  escalated: [TriangleAlert, "text-critical"],
  rto_confirmed: [Undo2, "text-muted-foreground"],
  opted_out: [CircleSlash, "text-muted-foreground"],
  closed: [CircleSlash, "text-muted-foreground"],
  in_conversation: [MessageCircle, "text-series"],
} as const;

export function StatusChip({ status }: { status: string }) {
  const [Icon, tone] = LOOK[status as keyof typeof LOOK] ?? [CircleDashed, "text-muted-foreground"];
  return (
    <span className="inline-flex items-center gap-1.5 text-sm whitespace-nowrap">
      <Icon aria-hidden className={`size-4 ${tone}`} />
      {label(STATUSES, status)}
    </span>
  );
}
