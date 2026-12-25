"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { BarChart3, Inbox, LayoutDashboard, PackageSearch, SlidersHorizontal } from "lucide-react";

import { NAV_ITEMS } from "@/constants/navigation";
import { cn } from "@/lib/utils";

const ICONS = {
  "/": LayoutDashboard,
  "/cases": PackageSearch,
  "/conversations": Inbox,
  "/analytics": BarChart3,
  "/brands": SlidersHorizontal,
} as const;

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden sticky top-0 h-screen w-56 shrink-0 border-r border-border bg-sidebar text-sidebar-foreground md:flex md:flex-col">
      <div className="border-b border-sidebar-border px-5 py-5">
        <p className="text-lg font-semibold">NDR Rescue</p>
        <p className="text-sm text-sidebar-foreground/70">Dellivery last mile</p>
      </div>
      <nav className="flex flex-1 flex-col gap-1 p-3">
        {NAV_ITEMS.map((item) => {
          const Icon = ICONS[item.href];
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
                active
                  ? "bg-sidebar-accent text-sidebar-accent-foreground"
                  : "text-sidebar-foreground/75 hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
              )}
            >
              <Icon className="size-4" />
              {item.label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
