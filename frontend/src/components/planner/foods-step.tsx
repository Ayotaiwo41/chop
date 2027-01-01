import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { label } from "@/lib/format";
import { ALLERGENS, DIETS, type Food, type Foods, type Preferences } from "@/lib/types";
import { cn } from "@/lib/utils";

import { Choice, Problem, Question, toggled } from "./fields";
import { FoodTile, type Mark } from "./food-tile";
import type { StepProps } from "./planner";

const WIDE_SPOTS = new Set([1, 5]);
const TILES_PER_PATTERN = 10;

type Props = StepProps & {
  foods: Foods;
  isMinor: boolean;
  noteResult: Preferences | null;
  noteError: string | null;
  isReading: boolean;
  onReadNote: () => void;
};

export function FoodsStep({ draft, update, foods, isMinor, noteResult, noteError, isReading, onReadNote }: Props) {
  const tabs = [...new Set(foods.ingredients.map((food) => food.tab))];
  const [tab, setTab] = useState("all");
  const [search, setSearch] = useState("");
  const [mode, setMode] = useState<"liked" | "disliked">("liked");

  const noteBox = useRef<HTMLDivElement>(null);
  const seenNote = useRef(noteResult);

  useEffect(() => {
    if (!noteResult || seenNote.current === noteResult) return;
    seenNote.current = noteResult;
    noteBox.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [noteResult]);

  const query = search.trim().toLowerCase();
  const shown = foods.ingredients.filter((food) =>
    query ? food.name.toLowerCase().includes(query) : tab === "all" || food.tab === tab,
  );

  function blockedBy(food: Food): string | null {
    const allergen = draft.allergies.find((item) => food.allergens?.includes(item));
    if (allergen) return `Has ${label(allergen).toLowerCase()}`;
    if (draft.allergies.length && !food.allergens) return "Allergens unknown";
    const diet = draft.diets.find((item) => !food.diets.includes(item));
    return diet ? `Not ${label(diet).toLowerCase()}` : null;
  }

  const markOf = (slug: string): Mark =>
    draft.liked.includes(slug) ? "liked" : draft.disliked.includes(slug) ? "disliked" : null;

  function tap(slug: string) {
    const isOff = markOf(slug) === mode;
    const without = (list: string[]) => list.filter((item) => item !== slug);
    update({
      liked: !isOff && mode === "liked" ? [...without(draft.liked), slug] : without(draft.liked),
      disliked: !isOff && mode === "disliked" ? [...without(draft.disliked), slug] : without(draft.disliked),
    });
  }

  const picked = draft.liked.length + draft.disliked.length;
  const newAllergies = noteResult?.suggested_allergies.filter((item) => !draft.allergies.includes(item)) ?? [];
  const newDiets = noteResult?.suggested_diets.filter((item) => !draft.diets.includes(item)) ?? [];

  return (
    <>
      <Question
        title="Any allergies?"
        hint="Recipes with these are removed by fixed rules, never by AI."
      >
        <div className="flex flex-wrap gap-2">
          {ALLERGENS.map((item) => (
            <Choice
              key={item}
              type="checkbox"
              checked={draft.allergies.includes(item)}
              onChange={() => update({ allergies: toggled(draft.allergies, item) })}
            >
              {label(item)}
            </Choice>
          ))}
        </div>
      </Question>

      <Question title="Do you follow a diet?">
        <div className="flex flex-wrap gap-2">
          {DIETS.map((item) => (
            <Choice
              key={item}
              type="checkbox"
              checked={draft.diets.includes(item)}
              onChange={() => update({ diets: toggled(draft.diets, item) })}
            >
              {label(item)}
            </Choice>
          ))}
        </div>
      </Question>

      <Question title="Tap the foods you like" hint="Chop uses as many as the budget allows. Skip this if you’re easy.">
        <div className="grid grid-cols-2 gap-2 md:grid-cols-[auto_auto_1fr]">
          <Choice name="mode" checked={mode === "liked"} onChange={() => setMode("liked")}>I like</Choice>
          <Choice name="mode" checked={mode === "disliked"} onChange={() => setMode("disliked")}>I don’t want</Choice>
          <input
            type="search"
            aria-label="Search foods"
            placeholder="Search foods"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="col-span-2 min-h-12 rounded-md md:col-span-1 border-2 border-input bg-transparent px-3 placeholder:text-muted-foreground"
          />
        </div>
        <div className="-mx-5 mt-3 flex gap-5 overflow-x-auto px-5 md:mx-0 md:flex-wrap md:gap-x-6 md:px-0">
          {["all", ...tabs].map((name) => (
            <button
              key={name}
              type="button"
              aria-pressed={!query && tab === name}
              onClick={() => {
                setTab(name);
                setSearch("");
              }}
              className={cn(
                "min-h-11 shrink-0 border-b-4 border-transparent text-muted-foreground",
                !query && tab === name && "border-block font-semibold text-foreground",
              )}
            >
              {label(name)}
            </button>
          ))}
        </div>
        <p aria-live="polite" className="mt-2 text-sm text-muted-foreground">
          {picked ? `${draft.liked.length} liked, ${draft.disliked.length} to leave out` : "Nothing picked yet"}
        </p>
        <div className="mt-2 grid grid-cols-3 gap-1.5 md:grid-cols-6">
          {shown.map((food, index) => (
            <FoodTile
              key={food.slug}
              food={food}
              mark={markOf(food.slug)}
              blockedBy={blockedBy(food)}
              isWide={WIDE_SPOTS.has(index % TILES_PER_PATTERN)}
              isTiltedLeft={index % 2 === 0}
              onTap={() => tap(food.slug)}
            />
          ))}
        </div>
        {!shown.length && <p>No foods match “{search}”. Try a shorter word.</p>}
      </Question>

      <Question title="Any cuisines you love?">
        <div className="flex flex-wrap gap-2">
          {foods.cuisines.map((cuisine) => (
            <Choice
              key={cuisine}
              type="checkbox"
              checked={draft.cuisines.includes(cuisine)}
              onChange={() => update({ cuisines: toggled(draft.cuisines, cuisine) })}
            >
              {cuisine}
            </Choice>
          ))}
        </div>
      </Question>

      {!isMinor && <Question
        title="Anything else?"
        hint="Notes are processed by Google. Leave out personal details, and mark allergies at the top of this page."
      >
        <Choice
          type="checkbox"
          className="mb-3"
          checked={draft.adult}
          onChange={() => update({ adult: !draft.adult })}
          detail="Lets Chop use AI to read your note and fill gaps with new recipes"
        >
          I’m 18 or older
        </Choice>
        <textarea
          aria-label="Your note"
          rows={3}
          maxLength={500}
          value={draft.note}
          disabled={!draft.adult}
          onChange={(event) => update({ note: event.target.value })}
          placeholder={draft.adult ? "I love spicy food, no mushrooms" : "Confirm your age above to write a note"}
          className="w-full rounded-md border-2 border-input bg-transparent p-3 placeholder:text-muted-foreground disabled:cursor-not-allowed disabled:opacity-60"
        />
        {draft.adult && !!draft.note.trim() && (
          <Button size="page" variant="frame" className="mt-2" disabled={isReading} onClick={onReadNote}>
            {isReading ? "Reading your note…" : "Add my note"}
          </Button>
        )}
        <div ref={noteBox} aria-live="polite" className="mt-3 space-y-3">
          {noteError && <Problem>{noteError}</Problem>}
          {noteResult && <NoteSummary result={noteResult} foods={foods} />}
          {(!!newAllergies.length || !!newDiets.length) && (
            <div className="border-l-4 border-block bg-card px-4 py-3">
              <p className="font-medium">Your note mentions these. Tap the ones Chop should follow.</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {newAllergies.map((item) => (
                  <Button key={item} size="page" onClick={() => update({ allergies: [...draft.allergies, item] })}>
                    Allergic to {label(item).toLowerCase()}
                  </Button>
                ))}
                {newDiets.map((item) => (
                  <Button key={item} size="page" onClick={() => update({ diets: [...draft.diets, item] })}>
                    {label(item)}
                  </Button>
                ))}
              </div>
            </div>
          )}
          {noteResult?.needs_allergy_check && (
            <p>Check the allergy list at the top. Chop only removes what’s marked there.</p>
          )}
        </div>
      </Question>}
    </>
  );
}

function NoteSummary({ result, foods }: { result: Preferences; foods: Foods }) {
  const names = (slugs: string[]) =>
    slugs.map((slug) => foods.ingredients.find((food) => food.slug === slug)?.name ?? label(slug)).join(", ");
  const lines = [
    result.liked.length && `Liked: ${names(result.liked)}`,
    result.disliked.length && `Left out: ${names(result.disliked)}`,
    result.cuisines.length && `Cuisines: ${result.cuisines.join(", ")}`,
  ].filter(Boolean);
  if (lines.length) return <p>Added from your note. {lines.join(". ")}.</p>;
  return <p>{result.used_ai ? "Nothing in your note matched Chop’s foods." : "Chop couldn’t read all of your note. Tap the foods above instead."}</p>;
}
