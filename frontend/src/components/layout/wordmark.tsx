import { cn } from "@/lib/utils";

/** A route that breaks and is picked up again. */
export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={cn("size-8 shrink-0", className)}>
      <rect width="32" height="32" rx="6" className="fill-primary" />
      <path
        d="M7 21h6a4 4 0 0 0 4-4v-2a4 4 0 0 1 4-4h1"
        fill="none"
        stroke="#fff"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeDasharray="9 4 40"
      />
      <circle cx="24" cy="11" r="2.75" fill="#fff" />
    </svg>
  );
}

export function Wordmark({ compact }: { compact?: boolean }) {
  return (
    <span className="flex items-center gap-3">
      <Mark />
      {compact ? (
        <span className="sr-only">NDR Rescue</span>
      ) : (
        <span className="leading-tight">
          <span className="block font-semibold">NDR Rescue</span>
          <span className="block text-sm text-muted-foreground">Dellivery last mile</span>
        </span>
      )}
    </span>
  );
}
