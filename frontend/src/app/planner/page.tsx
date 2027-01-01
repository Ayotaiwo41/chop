import type { Metadata } from "next";
import { Suspense } from "react";

import { Planner } from "@/components/planner/planner";

export const metadata: Metadata = { title: "Plan your meals" };

export default function PlannerPage() {
  return (
    <main className="bound-page">
      <Suspense fallback={<p>Opening the cookbook…</p>}>
        <Planner />
      </Suspense>
    </main>
  );
}
