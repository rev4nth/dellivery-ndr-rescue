import type { Metadata } from "next";
import { Suspense } from "react";

import { Analytics } from "@/components/desk/analytics";
import { Loading } from "@/components/desk/states";

export const metadata: Metadata = { title: "Analytics" };

export default function Page() {
  return (
    <Suspense fallback={<Loading />}>
      <Analytics />
    </Suspense>
  );
}
