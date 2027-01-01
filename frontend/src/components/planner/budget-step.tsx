import { count, label } from "@/lib/format";
import { VARIETIES, type Variety } from "@/lib/types";

import { Choice, Field, Question } from "./fields";
import type { StepProps } from "./planner";

const SHARE: Record<Variety, number> = { meal_prep: 4, balanced: 2, max: 1 };

export function BudgetStep({ draft, update }: StepProps) {
  const meals = Number(draft.meals) || 0;
  return (
    <>
      <Question title="What can you spend?" hint="For this whole shopping trip, before tax.">
        <Field
          label="Budget"
          prefix="$"
          className="max-w-48"
          inputMode="decimal"
          maxLength={7}
          value={draft.budget}
          onChange={(event) => update({ budget: event.target.value.replace(/[^\d.]/g, "") })}
        />
      </Question>
      <Question
        title="How many meals?"
        hint="One meal is one person eating once. Three dinners for a family of four is 12 meals."
      >
        <Field
          label="Meals"
          className="max-w-48"
          inputMode="numeric"
          maxLength={2}
          value={draft.meals}
          onChange={(event) => update({ meals: event.target.value.replace(/\D/g, "") })}
        />
      </Question>
      <Question title="How much variety?">
        <div className="grid gap-2 sm:grid-cols-3">
          {VARIETIES.map((variety) => (
            <Choice
              key={variety}
              name="variety"
              checked={draft.variety === variety}
              onChange={() => update({ variety })}
              detail={meals ? `Up to ${count(Math.ceil(meals / SHARE[variety]), "recipe")}` : undefined}
            >
              {label(variety)}
            </Choice>
          ))}
        </div>
      </Question>
    </>
  );
}
