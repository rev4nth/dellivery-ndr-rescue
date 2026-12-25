import type { Metadata } from "next";
import { Suspense } from "react";

import { Overview } from "@/components/desk/overview";
import { Loading } from "@/components/desk/states";

export const metadata: Metadata = { title: "Overview" };

export default function Page() {
  return (
    <Suspense fallback={<Loading />}>
      <Overview />
    </Suspense>
  );
}
