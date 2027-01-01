import { FavoriteButton } from "@/components/account/save-buttons";
import { FoodArt } from "@/components/art/food-art";
import { shapeFor } from "@/components/art/shapes";
import { count, label, weight } from "@/lib/format";
import type { PlannedRecipe } from "@/lib/types";

type Props = { planned: PlannedRecipe; names: Map<string, string> };

export function RecipeCard({ planned: { recipe, meals, macros_per_meal: macros }, names }: Props) {
  const shapes = [...new Set(recipe.ingredients.map((item) => shapeFor(item.slug)))]
    .filter((shape) => shape !== "leafyBowl")
    .slice(0, 3);
  return (
    <article className="paper overflow-hidden rounded-md">
      <div className="block-ink flex justify-center gap-4 py-5">
        {shapes.map((shape) => <FoodArt key={shape} shape={shape} className="h-20" />)}
      </div>
      <div className="p-5">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-2xl">{recipe.name}</h3>
          <FavoriteButton recipe={recipe} />
        </div>
        {recipe.is_ai_draft && (
          <p className="mt-2 inline-block bg-mustard px-2 py-0.5 text-sm font-semibold text-[#2a1816]">
            AI draft, not cooked yet
          </p>
        )}
        <p className="mt-1">
          Makes {count(meals, "meal")} with {Math.round(macros.kcal)} calories and {Math.round(macros.protein_g)} g protein
          {meals > 1 && " each"}
        </p>
        <p className="text-muted-foreground">
          {recipe.minutes} minutes, {recipe.equipment.map((item) => label(item).toLowerCase()).join(" and ")}
        </p>
        <p className="mt-3 -rotate-1 font-note text-3xl leading-none text-print">{recipe.tip}</p>
        <details className="mt-3">
          <summary className="inline-flex min-h-11 cursor-pointer items-center font-semibold underline underline-offset-4">
            How to make it
          </summary>
          <h4 className="mt-2 font-semibold">For {meals === 1 ? "your 1 meal" : `all ${meals} meals`}</h4>
          <ul className="mt-1 grid gap-x-6 sm:grid-cols-2">
            {recipe.ingredients.map((item) => (
              <li key={item.slug} className="flex justify-between border-b py-1.5">
                <span>{names.get(item.slug) ?? label(item.slug)}</span>
                <span className="tabular-nums">{weight(item.grams * meals)}</span>
              </li>
            ))}
          </ul>
          <ol className="mt-4 list-decimal space-y-2 pl-5">
            {recipe.steps.map((step) => <li key={step}>{step}</li>)}
          </ol>
        </details>
      </div>
    </article>
  );
}
