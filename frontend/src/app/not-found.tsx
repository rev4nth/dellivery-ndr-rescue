import Link from "next/link";

import { Wordmark } from "@/components/layout/wordmark";

export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-content-center gap-6 bg-card p-8">
      <Wordmark />
      <div>
        <h1 className="text-xl font-semibold">This page does not exist</h1>
        <p className="mt-1 text-muted-foreground">
          <Link href="/" className="text-primary underline underline-offset-4">
            Go to the overview
          </Link>
        </p>
      </div>
    </main>
  );
}
