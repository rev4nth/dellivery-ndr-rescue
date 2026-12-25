import type { Metadata } from "next";
import { Suspense } from "react";

import { Brands } from "@/components/desk/brands";
import { Loading } from "@/components/desk/states";

export const metadata: Metadata = { title: "Brand settings" };

export default function Page() {
  return (
    <Suspense fallback={<Loading />}>
      <Brands />
    </Suspense>
  );
}
