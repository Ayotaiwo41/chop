import type { Metadata } from "next";
import { Suspense } from "react";

import { PlanLoader } from "@/components/plan/plan-loader";

export const metadata: Metadata = { title: "Your plan", robots: { index: false } };

export default function PlanPage({ params }: PageProps<"/plans/[id]">) {
  return (
    <main className="bound-page">
      <Suspense fallback={<p>Opening your plan…</p>}>
        {params.then(({ id }) => <PlanLoader key={id} id={id} />)}
      </Suspense>
    </main>
  );
}
