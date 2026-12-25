import { Suspense } from "react";

import { CasesTable } from "@/components/desk/cases-table";
import { Skeleton } from "@/components/ui/skeleton";

export default function Page() {
  return (
    <div className="space-y-5">
      <h2 className="text-xl font-semibold">NDR cases</h2>
      <Suspense fallback={<Skeleton className="h-96 w-full" />}>
        <CasesTable />
      </Suspense>
    </div>
  );
}
