import { ExternalLink } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { SavePlanButton } from "@/components/account/save-buttons";
import { Button, buttonVariants } from "@/components/ui/button";
import { count, dollars, label, weight } from "@/lib/format";
import type { Plan, ShoppingItem } from "@/lib/types";

import { CountUp } from "./count-up";
import { RecipeCard } from "./recipe-card";

function listText(plan: Plan): string {
  const packages = plan.shopping_list.flatMap((item) =>
    item.packages.map((pack) => `- ${pack.count} x ${pack.name} (${pack.size}), ${dollars(pack.price_cents * pack.count)}`),
  );
  return [
    `Chop shopping list for ${label(plan.store)}`,
    ...packages,
    `Total: ${dollars(plan.total_cents)} (${plan.price_label})`,
    ...(plan.pantry.length
      ? [`You should already have: ${plan.pantry.map((item) => item.name.toLowerCase()).join(", ")}`]
      : []),
  ].join("\n");
}

export function PlanView({ plan }: { plan: Plan }) {
  const [status, setStatus] = useState<string | null>(null);
  const names = new Map([...plan.shopping_list, ...plan.pantry].map((item) => [item.ingredient, item.name]));
  const left = plan.budget_cents - plan.total_cents;
  const macros = plan.average_macros;

  async function copy(text: string, done: string) {
    try {
      await navigator.clipboard.writeText(text);
      setStatus(done);
    } catch {
      setStatus("Your browser blocked copying. Select the text and copy it instead.");
    }
  }

  return (
    <>
      <h1 className="text-4xl md:text-5xl">
        {count(plan.meals, "meal")} for <CountUp cents={plan.total_cents} />
      </h1>
      <p className="mt-2 text-lg text-muted-foreground">
        {left >= 0 ? `${dollars(left)} left of your ${dollars(plan.budget_cents)}` : `${dollars(-left)} over your ${dollars(plan.budget_cents)}`}
        . {dollars(plan.cost_per_meal_cents)} a meal at {label(plan.store)}, {plan.price_label}.
      </p>

      {plan.missed.length > 0 && (
        <div className="mt-6 border-l-4 border-mustard bg-card px-4 py-3">
          <h2 className="text-lg">What didn’t fit</h2>
          <ul>{plan.missed.map((item) => <li key={item}>{item}.</li>)}</ul>
        </div>
      )}
      {plan.notices.length > 0 && (
        <ul className="mt-6 max-w-prose space-y-1 border-l-4 border-block bg-card px-4 py-3">
          {plan.notices.map((notice) => <li key={notice}>{notice}</li>)}
        </ul>
      )}

      <div className="mt-10 grid gap-12 lg:grid-cols-[3fr_2fr]">
        <section aria-labelledby="recipes">
          <h2 id="recipes" className="text-3xl">What you’ll cook</h2>
          <p className="mt-1 text-muted-foreground">
            An average meal has {Math.round(macros.kcal)} calories, {Math.round(macros.protein_g)} g protein,{" "}
            {Math.round(macros.carbs_g)} g carbs, {Math.round(macros.fat_g)} g fat and {Math.round(macros.fiber_g)} g fiber.
            Estimates, not medical advice.
          </p>
          <div className="mt-5 space-y-6">
            {plan.recipes.map((planned) => <RecipeCard key={planned.recipe.slug} planned={planned} names={names} />)}
          </div>
        </section>

        <section aria-labelledby="shopping">
          <h2 id="shopping" className="text-3xl">What to buy</h2>
          <ul className="mt-3">{plan.shopping_list.map((item) => <ShoppingRow key={item.ingredient} item={item} />)}</ul>
          <p className="flex justify-between py-3 text-xl font-bold">
            <span>Total</span>
            <span className="tabular-nums">{dollars(plan.total_cents)}</span>
          </p>
          <p className="text-sm text-muted-foreground">{label(plan.price_label)}.</p>
          <div className="mt-4 grid gap-2">
            {plan.id && <SavePlanButton id={plan.id} />}
            <Button size="page" onClick={() => copy(listText(plan), "List copied.")}>Copy list</Button>
            <a href={plan.store_website} target="_blank" rel="noreferrer" className={buttonVariants({ size: "page", variant: "frame" })}>
              Open {label(plan.store)}’s site <ExternalLink aria-hidden="true" />
              <span className="sr-only">(new tab)</span>
            </a>
            {plan.id && (
              <Button size="page" variant="frame" onClick={() => copy(`${location.origin}/plans/${plan.id}`, "Link copied. Prices are looked up again when it’s opened.")}>
                Copy share link
              </Button>
            )}
          </div>
          <p role="status" className="mt-2 min-h-6 font-medium">{status}</p>

          {plan.pantry.length > 0 && (
            <>
              <h3 className="mt-6 text-xl">You should already have</h3>
              <p className="mt-1 text-muted-foreground">These aren’t in the total.</p>
              <ul className="mt-2">
                {plan.pantry.map((item) => (
                  <li key={item.ingredient} className="flex justify-between border-b py-2">
                    <span>{item.name}</span>
                    <span className="text-muted-foreground tabular-nums">{weight(item.grams)}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
          <Link href="/planner?step=budget" className="mt-6 inline-flex min-h-11 items-center font-semibold underline underline-offset-4">
            Change my choices
          </Link>
        </section>
      </div>
    </>
  );
}

function ShoppingRow({ item }: { item: ShoppingItem }) {
  return (
    <li className="border-b py-3">
      {item.packages.map((pack) => (
        <div key={pack.product_id} className="flex justify-between gap-4">
          <span>
            {pack.count > 1 && <strong>{pack.count} × </strong>}
            {pack.name}
            <span className="text-muted-foreground">, {pack.size}</span>
          </span>
          <span className="text-right font-semibold tabular-nums">
            {dollars(pack.price_cents * pack.count)}
            {pack.regular_price_cents > pack.price_cents && (
              <span className="block text-sm font-normal text-muted-foreground">
                usually {dollars(pack.regular_price_cents * pack.count)}
              </span>
            )}
          </span>
        </div>
      ))}
      {item.leftover_grams > 0 && (
        <p className="text-sm text-muted-foreground">
          {weight(item.leftover_grams)} of {item.name.toLowerCase()} left over
        </p>
      )}
    </li>
  );
}
