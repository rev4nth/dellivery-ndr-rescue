import { Suspense } from "react";

import { Analytics } from "@/components/desk/analytics";
import { Skeleton } from "@/components/ui/skeleton";

export default function Page() {
  return (
    <div className="space-y-5">
      <h2 className="text-xl font-semibold">Analytics</h2>
      <Suspense fallback={<Skeleton className="h-96 w-full" />}>
        <Analytics />
      </Suspense>
    </div>
  );
}
