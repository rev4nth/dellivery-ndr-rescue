import { CircleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

export const FIELD =
  "h-9 rounded-md border border-input bg-card px-2.5 text-sm outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/30 aria-invalid:border-critical";

export function Panel({
  title,
  note,
  action,
  className,
  children,
}: {
  title: string;
  note?: ReactNode;
  action?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={cn("rounded-lg border border-border bg-card", className)}>
      <header className="flex items-start justify-between gap-4 px-5 pt-4">
        <div>
          <h2 className="text-sm font-semibold">{title}</h2>
          {note ? <p className="mt-0.5 text-sm text-muted-foreground">{note}</p> : null}
        </div>
        {action}
      </header>
      <div className="px-5 pt-3 pb-5">{children}</div>
    </section>
  );
}

export function Empty({
  icon: Icon,
  title,
  children,
}: {
  icon?: LucideIcon;
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center px-6 py-10 text-center text-sm">
      {Icon ? <Icon aria-hidden className="mb-3 size-6 text-muted-foreground" /> : null}
      <p className="font-medium">{title}</p>
      {children ? <p className="mt-1 max-w-xs text-muted-foreground">{children}</p> : null}
    </div>
  );
}

export function Problem({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-lg border border-critical/30 bg-critical-soft p-4 text-sm"
    >
      <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-critical" />
      <div>
        <p className="font-medium">This could not be loaded</p>
        <p className="mt-0.5">{error.message}</p>
        <Button variant="outline" className="mt-3" onClick={retry}>
          Try again
        </Button>
      </div>
    </div>
  );
}

/** Data is on screen but the last refresh failed, so it may be out of date. */
export function Stale() {
  return (
    <p role="status" className="mb-4 rounded-lg bg-warning-soft px-4 py-2 text-sm text-warning">
      The last refresh failed. These figures may be out of date.
    </p>
  );
}

export const Loading = ({ rows = 6 }: { rows?: number }) => (
  <div aria-busy className="space-y-3">
    <Skeleton className="h-28 w-full" />
    {Array.from({ length: rows }, (_, index) => (
      <Skeleton key={index} className="h-12 w-full" />
    ))}
  </div>
);
