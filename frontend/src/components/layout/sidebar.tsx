"use client";

import { LogOut, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Wordmark } from "@/components/layout/wordmark";
import { Button } from "@/components/ui/button";
import { NAV_ITEMS } from "@/constants/navigation";
import { signOut } from "@/lib/session";
import { cn } from "@/lib/utils";

export function NavContent({
  operator,
  compact,
  onNavigate,
  onToggle,
}: {
  operator: string;
  compact?: boolean;
  onNavigate?: () => void;
  onToggle?: () => void;
}) {
  const pathname = usePathname();
  return (
    <div className="flex h-full flex-col">
      <div className={cn("flex h-16 items-center px-4", compact && "justify-center px-0")}>
        <Link href="/" onClick={onNavigate} title="Go to the overview">
          <Wordmark compact={compact} />
        </Link>
      </div>
      <nav aria-label="Main" className="flex flex-1 flex-col gap-0.5 px-3 py-3">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              title={compact ? label : undefined}
              className={cn(
                "flex h-10 items-center gap-3 rounded-lg px-3 text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                compact && "justify-center px-0",
                active
                  ? "bg-accent-soft font-medium text-primary"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground",
              )}
            >
              <Icon aria-hidden className="size-[1.125rem] shrink-0" />
              <span className={compact ? "sr-only" : ""}>{label}</span>
            </Link>
          );
        })}
      </nav>
      <div className="space-y-1 border-t border-border p-3">
        <div className={cn("flex items-center gap-2", compact && "flex-col")}>
          {compact ? null : (
            <p className="min-w-0 flex-1 truncate px-3 text-sm" title={operator}>
              {operator}
              <span className="block text-muted-foreground">Operator</span>
            </p>
          )}
          <Button
            variant="ghost"
            size="icon-lg"
            aria-label="Sign out"
            title="Sign out"
            onClick={() => signOut()}
          >
            <LogOut aria-hidden />
          </Button>
          {onToggle ? (
            <Button
              variant="ghost"
              size="icon-lg"
              aria-label={compact ? "Expand the menu" : "Collapse the menu"}
              title={compact ? "Expand the menu" : "Collapse the menu"}
              onClick={onToggle}
            >
              {compact ? <PanelLeftOpen aria-hidden /> : <PanelLeftClose aria-hidden />}
            </Button>
          ) : null}
        </div>
      </div>
    </div>
  );
}
