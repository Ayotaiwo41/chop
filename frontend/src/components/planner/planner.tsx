"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { use, useEffect, useRef, useState } from "react";
import { browser } from "react-dom";

import { Button } from "@/components/ui/button";
import { errorText, getFoods, getTargets, makePlan, readNote } from "@/lib/api";
import { type Body, type Draft, EMPTY_BODY, isMinor, loadDraft, planRequest, problemWith, saveDraft, type Step, STEPS, targetsRequest } from "@/lib/draft";
import { dollars } from "@/lib/format";
import { rememberPlan } from "@/lib/latest-plan";
import type { Foods, Preferences } from "@/lib/types";
import { cn } from "@/lib/utils";

import { BudgetStep } from "./budget-step";
import { Problem } from "./fields";
import { FoodsStep } from "./foods-step";
import { GoalStep } from "./goal-step";
import { KitchenStep } from "./kitchen-step";
import { StoreStep } from "./store-step";

export type StepProps = { draft: Draft; update: (change: Partial<Draft>) => void };

const TITLES: Record<Step, string> = {
  store: "Where do you shop?",
  goal: "What’s the goal?",
  foods: "What do you like to eat?",
  kitchen: "What’s your kitchen like?",
  budget: "What’s the budget?",
};
const SHORT: Record<Step, string> = { store: "Store", goal: "Goal", foods: "Foods", kitchen: "Kitchen", budget: "Budget" };

type Refusal = { message: string; smallestCents: number | null };

export function Planner() {
  use(browser("The form is kept in this tab's storage."));
  const router = useRouter();
  const param = useSearchParams().get("step");
  const index = Math.max(0, STEPS.findIndex((name) => name === param));
  const step = STEPS[index];

  const [savedDraft, setDraft] = useState(loadDraft);
  const [body, setBody] = useState<Body>(EMPTY_BODY);
  const minor = isMinor(body);
  const draft = { ...savedDraft, adult: savedDraft.adult && !minor };
  const [foods, setFoods] = useState<Foods | string | null>(null);
  const [foodsTry, setFoodsTry] = useState(0);
  const [problem, setProblem] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<Refusal | null>(null);
  const [isPlanning, setIsPlanning] = useState(false);
  const [note, setNote] = useState<{ text: string; result: Preferences } | null>(null);
  const [noteError, setNoteError] = useState<string | null>(null);
  const [isReading, setIsReading] = useState(false);
  const [hasTurned, setHasTurned] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const seenStep = useRef(step);

  useEffect(() => saveDraft(savedDraft), [savedDraft]);

  useEffect(() => {
    let isCurrent = true;
    void getFoods().catch(errorText).then((result) => {
      if (isCurrent) setFoods(result);
    });
    return () => {
      isCurrent = false;
    };
  }, [foodsTry]);

  useEffect(() => {
    if (seenStep.current === step) return;
    seenStep.current = step;
    window.scrollTo(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, [step]);

  function update(change: Partial<Draft>) {
    setProblem(null);
    setRefusal(null);
    setDraft((current) => ({ ...current, ...change }));
  }

  function goTo(next: Step) {
    setProblem(null);
    setRefusal(null);
    setHasTurned(true);
    window.history.pushState(null, "", `?step=${next}`);
  }

  async function addNote(): Promise<Preferences | null> {
    const text = draft.note.trim();
    setIsReading(true);
    setNoteError(null);
    try {
      const result = await readNote(text, draft.adult);
      setNote({ text, result });
      setDraft((current) => ({
        ...current,
        liked: [...new Set([...current.liked, ...result.liked])].filter((slug) => !result.disliked.includes(slug)),
        disliked: [...new Set([...current.disliked, ...result.disliked])].filter((slug) => !result.liked.includes(slug)),
        cuisines: [...new Set([...current.cuisines, ...result.cuisines])],
      }));
      return result;
    } catch (error) {
      setNoteError(errorText(error));
      return null;
    } finally {
      setIsReading(false);
    }
  }

  async function plan(budget = draft.budget) {
    const ready = { ...draft, budget };
    setDraft(ready);
    setProblem(null);
    setRefusal(null);
    setIsPlanning(true);
    try {
      const { daily } = await getTargets(targetsRequest(ready, body));
      const { plan: made, message, smallest_budget_cents } = await makePlan(planRequest(ready, daily));
      if (made) {
        rememberPlan(made);
        router.push(`/plans/${made.id ?? "unsaved"}`);
        return;
      }
      setRefusal({ message: message ?? "No plan fits those choices.", smallestCents: smallest_budget_cents });
    } catch (error) {
      setProblem(errorText(error));
    }
    setIsPlanning(false);
  }

  async function next() {
    const found = problemWith(step, draft);
    if (found) return setProblem(found);
    if (step === "foods" && draft.adult && draft.note.trim() && draft.note.trim() !== note?.text) {
      const result = await addNote();
      if (!result) return;
      if (result.needs_allergy_check || result.suggested_diets.length) {
        return setProblem("Your note mentions an allergy or diet. Check it above, then continue.");
      }
    }
    if (index < STEPS.length - 1) return goTo(STEPS[index + 1]);
    const firstBad = STEPS.find((name) => problemWith(name, draft));
    if (firstBad) {
      goTo(firstBad);
      return setProblem(problemWith(firstBad, draft));
    }
    await plan();
  }

  if (isPlanning) return <Planning store={draft.store === "kroger"} />;

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void next();
      }}
    >
      <nav aria-label="Steps">
        <p className="text-muted-foreground md:hidden">Step {index + 1} of {STEPS.length}</p>
        <ol className="hidden gap-6 md:flex">
          {STEPS.map((name, position) => (
            <li key={name}>
              <button
                type="button"
                disabled={position >= index}
                aria-current={name === step ? "step" : undefined}
                onClick={() => goTo(name)}
                className={cn(
                  "min-h-11 border-b-4 border-transparent text-muted-foreground",
                  position < index && "cursor-pointer text-foreground underline underline-offset-4",
                  name === step && "border-block font-semibold text-foreground",
                )}
              >
                {SHORT[name]}
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <div key={step} className={cn(hasTurned && "page-turn")}>
        <h1 ref={heading} tabIndex={-1} className="mt-2 mb-8 text-4xl outline-none md:mt-6 md:text-5xl">
          {TITLES[step]}
        </h1>

        {step === "store" && <StoreStep draft={draft} update={update} />}
        {step === "goal" && (
          <GoalStep draft={savedDraft} update={update} body={body} updateBody={(change) => setBody((now) => ({ ...now, ...change }))} />
        )}
        {step === "foods" && !foods && <p role="status">Setting out the foods…</p>}
        {step === "foods" && typeof foods === "string" && (
          <div className="space-y-3">
            <Problem>{foods}</Problem>
            <Button size="page" variant="frame" onClick={() => { setFoods(null); setFoodsTry((tries) => tries + 1); }}>
              Try again
            </Button>
          </div>
        )}
        {step === "foods" && foods && typeof foods !== "string" && (
          <FoodsStep
            draft={draft}
            update={update}
            foods={foods}
            isMinor={minor}
            noteResult={note?.result ?? null}
            noteError={noteError}
            isReading={isReading}
            onReadNote={() => void addNote()}
          />
        )}
        {step === "kitchen" && <KitchenStep draft={draft} update={update} />}
        {step === "budget" && <BudgetStep draft={draft} update={update} />}
      </div>

      <div className="sticky bottom-0 z-10 -mx-5 mt-10 space-y-3 border-t-2 bg-background px-5 py-4 md:mx-0 md:px-0">
        {problem && <Problem>{problem}</Problem>}
        {refusal && (
          <Problem>
            {refusal.message}
            {refusal.smallestCents && (
              <Button size="page" className="mt-3 flex" onClick={() => void plan(((refusal.smallestCents ?? 0) / 100).toFixed(2))}>
                Plan with {dollars(refusal.smallestCents)}
              </Button>
            )}
          </Problem>
        )}
        <div className="flex gap-3">
          {index > 0 && (
            <Button size="page" variant="frame" onClick={() => goTo(STEPS[index - 1])}>Back</Button>
          )}
          <Button type="submit" size="page" className="flex-1 md:flex-none md:px-10" disabled={isReading}>
            {step === "budget" ? "Make my plan" : `Next: ${SHORT[STEPS[index + 1]].toLowerCase()}`}
          </Button>
        </div>
      </div>
    </form>
  );
}

function Planning({ store }: { store: boolean }) {
  return (
    <div role="status" className="flex min-h-80 flex-col justify-center gap-3">
      <h1 className="text-4xl md:text-5xl">Making your plan</h1>
      <p className="max-w-prose text-lg">
        {store ? "Checking today’s prices at your Kroger" : "Adding up estimated prices"}, then working out which recipes share the
        most packages. This can take up to half a minute.
      </p>
      <div aria-hidden="true" className="mt-4 flex gap-1.5">
        {[0, 1, 2, 3].map((tile) => (
          <span key={tile} className="size-10 animate-pulse rounded-sm bg-block" style={{ animationDelay: `${tile * 200}ms` }} />
        ))}
      </div>
    </div>
  );
}
