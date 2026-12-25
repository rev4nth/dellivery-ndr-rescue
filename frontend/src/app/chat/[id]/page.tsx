import type { Metadata } from "next";
import { Suspense } from "react";

import { CustomerChat } from "@/components/chat/customer-chat";

export const metadata: Metadata = {
  title: { absolute: "Your Dellivery parcel" },
  robots: { index: false },
};

export default function ChatPage() {
  return (
    <Suspense fallback={<p className="p-6 text-center text-sm">Loading your chat…</p>}>
      <CustomerChat />
    </Suspense>
  );
}
