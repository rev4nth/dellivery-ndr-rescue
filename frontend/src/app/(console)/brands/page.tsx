import { Suspense } from "react";

import { Brands } from "@/components/desk/brands";
import { Skeleton } from "@/components/ui/skeleton";

export default function Page() {
  return (
    <div className="space-y-5">
      <h2 className="text-xl font-semibold">Brand settings</h2>
      <Suspense fallback={<Skeleton className="h-96 w-full" />}>
        <Brands />
      </Suspense>
    </div>
  );
}
