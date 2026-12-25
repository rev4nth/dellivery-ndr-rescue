import { Suspense } from "react";

import { Overview } from "@/components/desk/overview";
import { Skeleton } from "@/components/ui/skeleton";

export default function Page() {
  return (
    <div className="space-y-5">
      <h2 className="text-xl font-semibold">Overview</h2>
      <Suspense fallback={<Skeleton className="h-96 w-full" />}>
        <Overview />
      </Suspense>
    </div>
  );
}
