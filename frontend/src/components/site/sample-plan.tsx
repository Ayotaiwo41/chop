import { FoodArt } from "@/components/art/food-art";
import { shapeFor } from "@/components/art/shapes";
import sample from "@/data/sample-plan.json";
import { count, dollars, label } from "@/lib/format";
import { cn } from "@/lib/utils";

export function SamplePlan() {
  return (
    <section aria-labelledby="sample" className="mx-auto w-full max-w-5xl px-5 py-14 md:py-20">
      <h2 id="sample" className="text-4xl">
        {count(sample.meals, "meal")} for {dollars(sample.total_cents)}
      </h2>
      <p className="mt-2 max-w-prose text-lg text-muted-foreground">
        A real plan Chop made on {sample.made_on}. The budget was {dollars(sample.budget_cents)}, the store was{" "}
        {label(sample.store)} and the request was Nigerian food. Prices are {sample.price_label}.
      </p>
      <div className="mt-8 grid items-start gap-10 md:grid-cols-2">
        <ul className="space-y-2">
          {sample.recipes.map((recipe, index) => (
            <li key={recipe.name} className="paper flex items-center gap-4 rounded-md p-3">
              <span className={cn("block-ink flex size-18 shrink-0 items-center justify-center rounded-sm", index % 2 ? "rotate-2" : "-rotate-2")}>
                <FoodArt shape={shapeFor(ART[recipe.name] ?? recipe.foods[0])} className="w-14" />
              </span>
              <span>
                <span className="font-heading text-xl leading-tight">{recipe.name}</span>
                <span className="block text-sm">
                  {count(recipe.meals, "meal")}, {recipe.kcal} calories and {recipe.protein_g} g protein{recipe.meals > 1 && " each"}
                </span>
              </span>
            </li>
          ))}
        </ul>
        <div>
          <h3 className="text-2xl">Shopping list</h3>
          <ul className="mt-2">
            {sample.shopping.map((item) => (
              <li key={item.name} className="flex justify-between gap-4 border-b py-1.5">
                <span>
                  {item.count > 1 && <strong>{item.count} × </strong>}
                  {item.name}<span className="text-muted-foreground">, {item.size}</span>
                </span>
                <span className="tabular-nums">{dollars(item.cents)}</span>
              </li>
            ))}
          </ul>
          <p className="flex justify-between py-3 text-xl font-bold">
            <span>Total, estimated</span>
            <span className="tabular-nums">{dollars(sample.total_cents)}</span>
          </p>
        </div>
      </div>
    </section>
  );
}

const ART: Record<string, string> = {
  "Gizdodo": "chicken-gizzard",
  "Plantain and egg sauce": "plantain",
  "Efo riro with chicken and rice": "spinach",
};
