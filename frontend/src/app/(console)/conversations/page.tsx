import type { Metadata } from "next";
import { Suspense } from "react";

import { Inbox } from "@/components/desk/inbox";
import { Loading } from "@/components/desk/states";

export const metadata: Metadata = { title: "Conversations" };

export default function Page() {
  return (
    <Suspense fallback={<Loading />}>
      <Inbox />
    </Suspense>
  );
}
