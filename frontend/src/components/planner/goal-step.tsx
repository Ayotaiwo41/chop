import { useEffect, useState } from "react";

import { errorText, getTargets } from "@/lib/api";
import { type Body, isMinor, targetsRequest } from "@/lib/draft";
import { label } from "@/lib/format";
import { ACTIVITIES, GOALS, type Goal, SEXES, type TargetsResponse } from "@/lib/types";

import { Choice, Field, Question, Select } from "./fields";
import type { StepProps } from "./planner";

const DETAILS: Record<Goal, string> = {
  maintain: "Eat about what you burn",
  cut: "15% fewer calories, more protein",
  bulk: "10% more calories, more protein",
  high_protein: "1.6 g per kg of body weight",
  high_fiber: "At least 14 g per 1,000 calories",
  lower_sodium: "At most 2,300 mg a day",
};

type Props = StepProps & { body: Body; updateBody: (change: Partial<Body>) => void };

export function GoalStep({ draft, update, body, updateBody }: Props) {
  const [targets, setTargets] = useState<TargetsResponse | string | null>(null);
  const minor = isMinor(body);

  useEffect(() => {
    let isCurrent = true;
    const timer = setTimeout(async () => {
      const result = await getTargets(targetsRequest(draft, body)).catch(errorText);
      if (isCurrent) setTargets(result);
    }, 400);
    return () => {
      isCurrent = false;
      clearTimeout(timer);
    };
  }, [draft, body]);

  const number = (key: keyof Body) => ({
    inputMode: "numeric" as const,
    maxLength: 4,
    value: String(body[key]),
    onChange: (event: React.ChangeEvent<HTMLInputElement>) =>
      updateBody({ [key]: event.target.value.replace(/\D/g, "") }),
  });

  function changeAge(age: string) {
    updateBody({ age });
    if (age && Number(age) < 18 && draft.goal === "cut") update({ goal: "maintain" });
  }

  return (
    <>
      <Question title="What are you eating for?" isTitleHidden>
        <div className="grid gap-2 sm:grid-cols-2">
          {GOALS.filter((goal) => !(goal === "cut" && minor)).map((goal) => (
            <Choice
              key={goal}
              name="goal"
              checked={draft.goal === goal}
              onChange={() => update({ goal })}
              detail={DETAILS[goal]}
            >
              {label(goal)}
            </Choice>
          ))}
        </div>
      </Question>

      <Question title="How many meals do you eat a day?">
        <div className="grid max-w-md grid-cols-6 gap-2">
          {[1, 2, 3, 4, 5, 6].map((meals) => (
            <Choice
              key={meals}
              name="meals-per-day"
              className="justify-center px-2 text-center [&>svg]:hidden"
              checked={draft.mealsPerDay === meals}
              onChange={() => update({ mealsPerDay: meals })}
            >
              {meals}
            </Choice>
          ))}
        </div>
      </Question>

      <details className="mt-9 rounded-md border-2 border-input p-4">
        <summary className="min-h-8 cursor-pointer font-heading text-xl">Fit it to your body (optional)</summary>
        <p className="mt-2 text-muted-foreground">
          Used once to work out your numbers. Chop never saves these, so they’re gone when you close or refresh the page.
        </p>
        <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Select
            label="Sex"
            value={body.sex}
            onChange={(event) => updateBody({ sex: event.target.value as Body["sex"] })}
          >
            <option value="">Choose</option>
            {SEXES.map((sex) => <option key={sex} value={sex}>{label(sex)}</option>)}
          </Select>
          <Field label="Age" {...number("age")} onChange={(event) => changeAge(event.target.value.replace(/\D/g, ""))} />
          <Field label="Height" suffix="ft" {...number("feet")} />
          <Field label="and" suffix="in" {...number("inches")} />
          <Field label="Weight" suffix="lb" {...number("pounds")} />
          <Select
            label="Activity"
            className="col-span-2"
            value={body.activity}
            onChange={(event) => updateBody({ activity: event.target.value as Body["activity"] })}
          >
            <option value="">Choose</option>
            {ACTIVITIES.map((level) => <option key={level} value={level}>{label(level)}</option>)}
          </Select>
        </div>
        <Choice
          type="checkbox"
          className="mt-4"
          checked={body.pregnant}
          onChange={() => updateBody({ pregnant: !body.pregnant })}
        >
          I’m pregnant or breastfeeding
        </Choice>
        {!minor && !body.pregnant && (
          <div className="mt-4 grid grid-cols-2 gap-4">
            <Field label="Or set calories a day" {...number("kcal")} />
            <Field label="Or set protein a day" suffix="g" {...number("protein")} />
          </div>
        )}
      </details>

      <div aria-live="polite" className="mt-6 min-h-24">
        {typeof targets === "string" && <p>{targets}</p>}
        {targets && typeof targets !== "string" && (
          <>
            {targets.per_meal && targets.daily && (
              <p className="font-heading text-lg">
                Aiming for {targets.per_meal.kcal.toLocaleString()} calories and {targets.per_meal.protein_g} g protein a
                meal, or {targets.daily.kcal.toLocaleString()} calories a day.
              </p>
            )}
            {targets.notices.map((notice) => <p key={notice} className="mt-1">{notice}</p>)}
            <p className="mt-1 text-sm text-muted-foreground">{targets.disclaimer}.</p>
          </>
        )}
      </div>
    </>
  );
}
