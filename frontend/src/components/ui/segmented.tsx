"use client";

import { cn } from "@/lib/utils";

/** A small set of views of the same data. Scrolls sideways inside itself on narrow screens. */
export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
  className,
}: {
  label: string;
  options: readonly { value: T; name: string; count?: number }[];
  value: T;
  onChange: (value: T) => void;
  className?: string;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className={cn("flex max-w-full gap-1 overflow-x-auto rounded-lg bg-muted p-1", className)}
    >
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
          className={cn(
            "h-8 shrink-0 rounded-md px-3 text-sm whitespace-nowrap outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
            option.value === value
              ? "bg-card font-medium shadow-[0_1px_2px_rgb(14_27_28/0.14)]"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {option.name}
          {option.count === undefined ? null : (
            <span className="figures ml-1.5 text-muted-foreground">{option.count}</span>
          )}
        </button>
      ))}
    </div>
  );
}
