"use client";

import { Dialog as Base } from "@base-ui/react/dialog";
import { X } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const PLACE = {
  center:
    "top-1/2 left-1/2 max-h-[calc(100dvh-2rem)] w-[min(30rem,calc(100vw-2rem))] -translate-x-1/2 -translate-y-1/2 rounded-xl border data-ending-style:opacity-0 data-starting-style:opacity-0",
  right:
    "inset-y-0 right-0 h-dvh w-[min(30rem,100vw)] border-l data-ending-style:translate-x-full data-starting-style:translate-x-full",
  left: "inset-y-0 left-0 h-dvh w-[min(18rem,85vw)] border-r data-ending-style:-translate-x-full data-starting-style:-translate-x-full",
};

/** One modal surface: a dialog in the middle, or a panel from either side. */
export function Modal({
  open,
  onOpenChange,
  title,
  description,
  side = "center",
  children,
  footer,
  bare,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: ReactNode;
  side?: keyof typeof PLACE;
  children?: ReactNode;
  footer?: ReactNode;
  /** The content brings its own header; the title is only read aloud. */
  bare?: boolean;
}) {
  return (
    <Base.Root open={open} onOpenChange={onOpenChange}>
      <Base.Portal>
        <Base.Backdrop className="fixed inset-0 z-40 bg-[#0e1b1c]/45 transition-opacity duration-150 data-ending-style:opacity-0 data-starting-style:opacity-0" />
        <Base.Popup
          className={cn(
            "fixed z-50 flex flex-col overflow-hidden border-border bg-card shadow-[0_12px_40px_rgb(14_27_28/0.18)] transition-[opacity,transform] duration-200 ease-out outline-none",
            PLACE[side],
          )}
        >
          {bare ? (
            <Base.Title className="sr-only">{title}</Base.Title>
          ) : (
            <header className="flex items-start justify-between gap-4 border-b border-border px-5 py-4">
              <div className="min-w-0">
                <Base.Title className="text-base font-semibold">{title}</Base.Title>
                {description ? (
                  <Base.Description render={<div />} className="mt-1 text-sm text-muted-foreground">
                    {description}
                  </Base.Description>
                ) : null}
              </div>
              <Base.Close render={<Button variant="ghost" size="icon" aria-label="Close" />}>
                <X aria-hidden />
              </Base.Close>
            </header>
          )}
          <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
          {footer ? (
            <footer className="flex flex-wrap justify-end gap-2 border-t border-border px-5 py-3">
              {footer}
            </footer>
          ) : null}
        </Base.Popup>
      </Base.Portal>
    </Base.Root>
  );
}
