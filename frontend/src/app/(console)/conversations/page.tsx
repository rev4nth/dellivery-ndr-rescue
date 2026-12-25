import { Suspense } from "react";

import { Inbox } from "@/components/desk/inbox";
import { Skeleton } from "@/components/ui/skeleton";

export default function Page() {
  return (
    <div className="space-y-5">
      <h2 className="text-xl font-semibold">Conversations</h2>
      <Suspense fallback={<Skeleton className="h-96 w-full" />}>
        <Inbox />
      </Suspense>
    </div>
  );
}
