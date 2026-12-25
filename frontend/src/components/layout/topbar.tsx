"use client";

import { Menu } from "lucide-react";
import { usePathname } from "next/navigation";

import { Button } from "@/components/ui/button";
import { NAV_ITEMS } from "@/constants/navigation";
import { usePoll } from "@/hooks/use-poll";
import { ago, olderThan } from "@/lib/format";
import { fetchWorker } from "@/services/desk";

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const pathname = usePathname();
  const page = NAV_ITEMS.find((item) => item.href === pathname);
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-border bg-card px-4 lg:px-6">
      <Button
        variant="ghost"
        size="icon-lg"
        className="-ml-2 lg:hidden"
        aria-label="Open the menu"
        onClick={onMenu}
      >
        <Menu aria-hidden />
      </Button>
      <nav aria-label="Breadcrumb" className="min-w-0 flex-1">
        <ol className="flex items-center gap-2 text-sm">
          <li className="hidden text-muted-foreground sm:block">Operations</li>
          <li aria-hidden className="hidden text-input sm:block">
            /
          </li>
          <li aria-current="page" className="truncate font-medium">
            {page?.label}
          </li>
        </ol>
      </nav>
      <span
        title="All cases come from Dellivery's TMS sandbox. No real customer is contacted."
        className="rounded-md border border-warning/40 bg-warning-soft px-2 py-0.5 text-sm whitespace-nowrap text-warning"
      >
        Sandbox<span className="max-sm:hidden"> data</span>
      </span>
      <FeedStatus />
    </header>
  );
}

function FeedStatus() {
  const { data, error } = usePoll("worker", fetchWorker, 15000);
  const feed = data?.ingestion;
  // The worker polls every two minutes, so ten minutes of silence means it has stopped.
  const stale = feed !== undefined && olderThan(feed.updated_at, 10);
  const failed = Boolean(error) || feed?.status === "failed" || stale;
  let text = "Checking the NDR feed";
  if (error) text = "API not reachable";
  else if (feed?.status === "never_run") text = "The worker has not run yet";
  else if (feed?.status === "failed") text = "Last NDR poll failed, will retry";
  else if (feed && stale) text = `NDR feed stopped ${ago(feed.updated_at)}`;
  else if (feed) text = `NDR feed ${ago(feed.updated_at)}`;
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
      <span
        aria-hidden
        className={`size-2 shrink-0 rounded-full ${failed ? "bg-critical" : data ? "bg-good" : "bg-input"}`}
      />
      {/* On a phone the dot is enough while all is well. */}
      <span className={failed ? "font-medium text-critical" : "max-sm:sr-only"}>{text}</span>
    </p>
  );
}
