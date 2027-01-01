"use client";

import Link from "next/link";
import { useState } from "react";

import { RecipeCard } from "@/components/plan/recipe-card";
import { Problem } from "@/components/planner/fields";
import { Button, buttonVariants } from "@/components/ui/button";
import { count, dollars, label } from "@/lib/format";
import type { SavedPlanSummary } from "@/lib/types";

import { useAccount } from "./account";

const NO_NAMES = new Map<string, string>();
const day = (date: string) =>
  new Date(date).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" });

export function SavedView() {
  const { status, saved, error, signIn, reload } = useAccount();

  if (status === "off") return <p>Saving isn’t set up on this copy of Chop.</p>;
  if (status === "checking") return <p role="status">Checking if you’re signed in…</p>;
  if (status === "out") {
    return (
      <>
        {error && <div className="mb-6"><Problem>{error}</Problem></div>}
        <p className="max-w-prose text-lg">
          Sign in to keep your plans and favorite recipes. You can make plans without an account.
        </p>
        <Button size="page" className="mt-6" onClick={signIn}>Continue with Google</Button>
        <p className="mt-4 max-w-prose text-muted-foreground">
          Chop gets your name, email address and profile picture from Google, and nothing else.{" "}
          <Link href="/about#privacy" className="font-semibold text-foreground underline underline-offset-4">
            What Chop keeps
          </Link>
        </p>
      </>
    );
  }

  return (
    <>
      {error && (
        <div className="mb-6 space-y-3">
          <Problem>{error}</Problem>
          <Button size="page" variant="frame" onClick={reload}>Try again</Button>
        </div>
      )}
      {!saved && !error && <p role="status">Getting your saved things…</p>}
      {saved && (
        <>
          <section aria-labelledby="plans">
            <h2 id="plans" className="text-3xl">Plans</h2>
            {saved.plans.length ? (
              <ul className="mt-4 space-y-3">{saved.plans.map((plan) => <PlanRow key={plan.id} plan={plan} />)}</ul>
            ) : (
              <>
                <p className="mt-2">No saved plans yet. Make one, then choose Save plan.</p>
                <Link href="/planner" className={buttonVariants({ size: "page", className: "mt-4" })}>Start a plan</Link>
              </>
            )}
          </section>
          <section aria-labelledby="favorites" className="mt-12">
            <h2 id="favorites" className="text-3xl">Favorite recipes</h2>
            {saved.favorites.length ? (
              <div className="mt-4 grid items-start gap-6 lg:grid-cols-2">
                {saved.favorites.map((item) => <RecipeCard key={item.recipe.slug} planned={item} names={NO_NAMES} />)}
              </div>
            ) : (
              <p className="mt-2">No favorites yet. Tap the heart on a recipe in any plan.</p>
            )}
          </section>
        </>
      )}
      <AccountControls />
    </>
  );
}

function PlanRow({ plan }: { plan: SavedPlanSummary }) {
  const { change, isBusy } = useAccount();
  const title = `${count(plan.meals, "meal")} from ${label(plan.store)}`;
  return (
    <li className="paper flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-md p-4">
      <div className="min-w-0 flex-1 basis-64">
        <h3 className="text-xl">
          <Link href={`/plans/${plan.id}`} className="underline underline-offset-4">{title}</Link>
        </h3>
        <p>{plan.recipes.join(", ")}</p>
        <p className="text-muted-foreground">Budget {dollars(plan.budget_cents)}, saved {day(plan.saved_at)}</p>
      </div>
      <Button
        size="page"
        variant="frame"
        disabled={isBusy}
        aria-label={`Remove ${title}, saved ${day(plan.saved_at)}`}
        onClick={() => void change("plans", plan.id, false)}
      >
        Remove
      </Button>
    </li>
  );
}

function AccountControls() {
  const { signOut, remove, isBusy } = useAccount();
  const [isSure, setIsSure] = useState(false);
  return (
    <section aria-labelledby="account" className="mt-12 border-t pt-6">
      <h2 id="account" className="text-2xl">Account</h2>
      {isSure ? (
        <div role="alert" className="mt-3 max-w-prose">
          <p>
            This deletes your account, your saved list and your favorites. You can’t undo it. Plans you’ve shared still
            open from their links, with nothing that points to you.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <Button size="page" disabled={isBusy} onClick={() => void remove()}>Delete my account</Button>
            <Button size="page" variant="frame" onClick={() => setIsSure(false)}>Keep it</Button>
          </div>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap gap-3">
          <Button size="page" variant="frame" onClick={signOut}>Sign out</Button>
          <Button size="page" variant="frame" onClick={() => setIsSure(true)}>Delete account…</Button>
        </div>
      )}
    </section>
  );
}
