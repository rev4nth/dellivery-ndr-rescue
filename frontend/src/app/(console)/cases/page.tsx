import type { Metadata } from "next";
import { Suspense } from "react";

import { CasesTable } from "@/components/desk/cases-table";
import { Loading } from "@/components/desk/states";

export const metadata: Metadata = { title: "NDR cases" };

export default function Page() {
  return (
    <Suspense fallback={<Loading />}>
      <CasesTable />
    </Suspense>
  );
}
