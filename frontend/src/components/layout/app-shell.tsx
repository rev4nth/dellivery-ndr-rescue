"use client";

import { useState, useSyncExternalStore, type ReactNode } from "react";

import { SignIn } from "@/components/auth/sign-in";
import { NavContent } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { Modal } from "@/components/ui/dialog";
import { ToastProvider } from "@/components/ui/toaster";
import { useOperator } from "@/hooks/use-session";
import { cn } from "@/lib/utils";

const COLLAPSED = "ndr-menu-collapsed";
const onStorage = (listener: () => void) => {
  window.addEventListener("ndr-menu", listener);
  return () => window.removeEventListener("ndr-menu", listener);
};
const isCollapsed = () => localStorage.getItem(COLLAPSED) === "1";

export function AppShell({ children }: { children: ReactNode }) {
  const operator = useOperator();
  const [menu, setMenu] = useState(false);
  const compact = useSyncExternalStore(onStorage, isCollapsed, () => false);
  const toggle = () => {
    localStorage.setItem(COLLAPSED, compact ? "0" : "1");
    window.dispatchEvent(new Event("ndr-menu"));
  };

  if (operator === null) return <div data-slot="skeleton" className="min-h-dvh" />;
  if (!operator) return <SignIn />;
  return (
    <ToastProvider>
      <a
        href="#content"
        className="sr-only z-50 rounded-md bg-primary px-4 py-2 text-primary-foreground focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <div className="flex min-h-dvh">
        <aside
          className={cn(
            "sticky top-0 hidden h-dvh shrink-0 border-r border-border bg-card lg:block",
            compact ? "w-16" : "w-60",
          )}
        >
          <NavContent operator={operator} compact={compact} onToggle={toggle} />
        </aside>
        <Modal open={menu} onOpenChange={setMenu} title="Menu" side="left" bare>
          <NavContent operator={operator} onNavigate={() => setMenu(false)} />
        </Modal>
        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar onMenu={() => setMenu(true)} />
          <main id="content" className="mx-auto w-full max-w-[100rem] flex-1 p-4 lg:p-6">
            {children}
          </main>
        </div>
      </div>
    </ToastProvider>
  );
}
