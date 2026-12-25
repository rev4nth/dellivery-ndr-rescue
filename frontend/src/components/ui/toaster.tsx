"use client";

import { Toast } from "@base-ui/react/toast";
import { CircleCheck, TriangleAlert, X } from "lucide-react";
import type { ReactNode } from "react";

export function ToastProvider({ children }: { children: ReactNode }) {
  return (
    <Toast.Provider timeout={5000}>
      {children}
      <Toast.Portal>
        <Toast.Viewport className="fixed right-4 bottom-4 z-60 flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2 outline-none">
          <Toasts />
        </Toast.Viewport>
      </Toast.Portal>
    </Toast.Provider>
  );
}

function Toasts() {
  const { toasts } = Toast.useToastManager();
  return toasts.map((toast) => (
    <Toast.Root
      key={toast.id}
      toast={toast}
      className="flex items-start gap-3 rounded-lg border border-border bg-card px-4 py-3 text-sm shadow-[0_8px_24px_rgb(14_27_28/0.16)] transition-[opacity,transform] duration-200 data-ending-style:opacity-0 data-starting-style:translate-y-2 data-starting-style:opacity-0"
    >
      {toast.type === "error" ? (
        <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-critical" />
      ) : (
        <CircleCheck aria-hidden className="mt-0.5 size-4 shrink-0 text-good" />
      )}
      <div className="min-w-0 flex-1">
        <Toast.Title className="font-medium" />
        <Toast.Description className="text-muted-foreground" />
      </div>
      <Toast.Close aria-label="Dismiss" className="text-muted-foreground hover:text-foreground">
        <X aria-hidden className="size-4" />
      </Toast.Close>
    </Toast.Root>
  ));
}

/** Say what happened after an action. Errors stay longer and are announced at once. */
export function useNotify() {
  const { add } = Toast.useToastManager();
  return {
    done: (title: string, description?: string) => add({ title, description }),
    failed: (cause: unknown, title = "That did not work") =>
      add({
        title,
        description: cause instanceof Error ? cause.message : undefined,
        type: "error",
        priority: "high",
        timeout: 9000,
      }),
  };
}
