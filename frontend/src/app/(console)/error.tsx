"use client";

import { Problem } from "@/components/desk/states";

export default function ErrorState({ reset }: { error: Error; reset: () => void }) {
  // The technical message goes to the browser console, not to the operator.
  return <Problem error={new Error("Something went wrong on this page.")} retry={reset} />;
}
