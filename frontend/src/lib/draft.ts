import { STORES } from "./types";
import type {
  Activity, Allergen, Diet, Equipment, Goal, PlanRequest, Sex, Skill, Store, StoreLocation, Targets,
  TargetsRequest, Variety,
} from "./types";

export type Draft = {
  store: Store | null;
  zip: string;
  location: StoreLocation | null;
  goal: Goal;
  mealsPerDay: number;
  liked: string[];
  disliked: string[];
  cuisines: string[];
  diets: Diet[];
  allergies: Allergen[];
  note: string;
  adult: boolean;
  maxMinutes: number;
  equipment: Equipment[];
  skill: Skill;
  budget: string;
  meals: string;
  variety: Variety;
};

/** Kept in memory only. Never add this to the saved draft. */
export type Body = {
  sex: Sex | "";
  age: string;
  feet: string;
  inches: string;
  pounds: string;
  activity: Activity | "";
  pregnant: boolean;
  kcal: string;
  protein: string;
};

export const EMPTY_BODY: Body = {
  sex: "", age: "", feet: "", inches: "", pounds: "", activity: "", pregnant: false, kcal: "", protein: "",
};

const NEW_DRAFT: Draft = {
  store: null,
  zip: "",
  location: null,
  goal: "maintain",
  mealsPerDay: 3,
  liked: [],
  disliked: [],
  cuisines: [],
  diets: [],
  allergies: [],
  note: "",
  adult: false,
  maxMinutes: 45,
  equipment: ["stovetop", "oven", "microwave"],
  skill: "comfortable",
  budget: "50",
  meals: "10",
  variety: "balanced",
};

const KEY = "chop-draft-1";

export function loadDraft(): Draft {
  try {
    const draft: Draft = { ...NEW_DRAFT, ...JSON.parse(sessionStorage.getItem(KEY) ?? "{}") };
    return draft.store && !STORES.includes(draft.store) ? { ...draft, store: null } : draft;
  } catch {
    return NEW_DRAFT;
  }
}

export function saveDraft(draft: Draft): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(draft));
  } catch {
    // Private browsing can block storage. The form still works without it.
  }
}

export const isMinor = (body: Body) => body.age !== "" && Number(body.age) < 18;

export function targetsRequest(draft: Draft, body: Body): TargetsRequest {
  const isComplete =
    body.sex && body.activity && body.age && body.feet && body.pounds;
  return {
    goal: draft.goal,
    body: isComplete
      ? {
          sex: body.sex as Sex,
          activity: body.activity as Activity,
          age: Number(body.age),
          height_cm: Math.round((Number(body.feet) * 12 + Number(body.inches)) * 25.4) / 10,
          weight_kg: Math.round(Number(body.pounds) * 4.5359237) / 10,
        }
      : null,
    pregnant_or_breastfeeding: body.pregnant,
    meals_per_day: draft.mealsPerDay,
    kcal_override: body.kcal ? Number(body.kcal) : null,
    protein_override_g: body.protein ? Number(body.protein) : null,
  };
}

export function planRequest(draft: Draft, targets: Targets | null): PlanRequest {
  if (!draft.store) throw new Error("A store is needed before planning.");
  return {
    store: draft.store,
    location_id: draft.store === "kroger" ? (draft.location?.id ?? null) : null,
    budget_cents: Math.round(Number(draft.budget) * 100),
    meals: Number(draft.meals),
    variety: draft.variety,
    meals_per_day: draft.mealsPerDay,
    targets,
    liked: draft.liked,
    disliked: draft.disliked,
    cuisines: draft.cuisines,
    diets: draft.diets,
    allergies: draft.allergies,
    max_minutes: draft.maxMinutes,
    equipment: draft.equipment,
    skill: draft.skill,
    adult_confirmed: draft.adult,
  };
}

export const STEPS = ["store", "goal", "foods", "kitchen", "budget"] as const;
export type Step = (typeof STEPS)[number];

export function problemWith(step: Step, draft: Draft): string | null {
  if (step === "store") {
    if (!draft.store) return "Pick a store to continue.";
    if (draft.store === "kroger" && !draft.location) return "Find your Kroger by ZIP code, then pick it.";
  }
  if (step === "kitchen" && !draft.equipment.length) return "Pick at least one thing you can cook with.";
  if (step === "budget") {
    const budget = Number(draft.budget);
    const meals = Number(draft.meals);
    if (!(budget >= 1 && budget <= 1000)) return "Enter a budget between $1 and $1,000.";
    if (!(Number.isInteger(meals) && meals >= 1 && meals <= 42)) return "Enter between 1 and 42 meals.";
  }
  return null;
}
