"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Problem } from "@/components/planner/fields";
import { Button, buttonVariants } from "@/components/ui/button";
import { errorText, getPlan } from "@/lib/api";
import { recallPlan } from "@/lib/latest-plan";
import type { Plan } from "@/lib/types";

import { PlanView } from "./plan-view";

const LOST = "This plan wasn’t saved, so it can’t be reopened.";

export function PlanLoader({ id }: { id: string }) {
  const [plan, setPlan] = useState<Plan | string | null>(() => recallPlan(id));
  const [tries, setTries] = useState(0);
  const isMissing = plan === null;

  useEffect(() => {
    if (!isMissing) return;
    let isCurrent = true;
    const load = id === "unsaved" ? Promise.resolve(LOST) : getPlan(id).then((found) => found.plan ?? LOST, errorText);
    void load.then((result) => {
      if (isCurrent) setPlan(result);
    });
    return () => {
      isCurrent = false;
    };
  }, [id, isMissing, tries]);

  if (plan === null) return <p role="status">Looking up today’s prices for this plan…</p>;
  if (typeof plan !== "string") return <PlanView plan={plan} />;
  return (
    <div className="space-y-4">
      <h1 className="text-4xl">This plan didn’t open</h1>
      <Problem>{plan}</Problem>
      <div className="flex gap-3">
        <Button size="page" variant="frame" onClick={() => { setPlan(null); setTries(tries + 1); }}>Try again</Button>
        <Link href="/planner" className={buttonVariants({ size: "page" })}>Start a new plan</Link>
      </div>
    </div>
  );
}
