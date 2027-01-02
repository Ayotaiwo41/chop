const ALL_STORES = ["kroger", "aldi", "lidl", "publix"] as const;
/** Kroger refuses some hosted servers, so it's offered only where this is turned on. */
export const HAS_KROGER = process.env.NEXT_PUBLIC_LIVE_KROGER === "true";
export const STORES = ALL_STORES.filter((store) => store !== "kroger" || HAS_KROGER);
export const GOALS = ["maintain", "cut", "bulk", "high_protein", "high_fiber", "lower_sodium"] as const;
export const ALLERGENS = [
  "milk", "eggs", "fish", "shellfish", "tree_nuts", "peanuts", "wheat", "soy", "sesame",
] as const;
export const DIETS = ["vegetarian", "vegan", "pescatarian", "gluten_free", "halal", "kosher"] as const;
export const EQUIPMENT = ["stovetop", "oven", "microwave", "air_fryer"] as const;
export const SKILLS = ["beginner", "comfortable", "confident"] as const;
export const VARIETIES = ["meal_prep", "balanced", "max"] as const;
export const ACTIVITIES = ["sedentary", "light", "moderate", "active", "very_active"] as const;
export const SEXES = ["woman", "man", "unspecified"] as const;

export type Store = (typeof ALL_STORES)[number];
export type Goal = (typeof GOALS)[number];
export type Allergen = (typeof ALLERGENS)[number];
export type Diet = (typeof DIETS)[number];
export type Equipment = (typeof EQUIPMENT)[number];
export type Skill = (typeof SKILLS)[number];
export type Variety = (typeof VARIETIES)[number];
export type Activity = (typeof ACTIVITIES)[number];
export type Sex = (typeof SEXES)[number];

export type StoreLocation = {
  id: string;
  store: Store;
  name: string;
  address: string;
  city: string;
  state: string;
  zip_code: string;
};

export type Food = {
  slug: string;
  name: string;
  tab: string;
  allergens: Allergen[] | null;
  diets: Diet[];
};

export type Foods = { ingredients: Food[]; cuisines: string[] };

export type Targets = {
  kcal: number;
  protein_g: number;
  fiber_g: number | null;
  sodium_mg: number | null;
};

export type TargetsRequest = {
  goal: Goal;
  body: {
    sex: Sex;
    age: number;
    height_cm: number;
    weight_kg: number;
    activity: Activity;
  } | null;
  pregnant_or_breastfeeding: boolean;
  meals_per_day: number;
  kcal_override: number | null;
  protein_override_g: number | null;
};

export type TargetsResponse = {
  daily: Targets | null;
  per_meal: Targets | null;
  notices: string[];
  disclaimer: string;
};

export type Preferences = {
  liked: string[];
  disliked: string[];
  cuisines: string[];
  suggested_diets: Diet[];
  suggested_allergies: Allergen[];
  needs_allergy_check: boolean;
  used_ai: boolean;
};

export type PlanRequest = {
  store: Store;
  location_id: string | null;
  budget_cents: number;
  meals: number;
  variety: Variety;
  meals_per_day: number;
  targets: Targets | null;
  liked: string[];
  disliked: string[];
  cuisines: string[];
  diets: Diet[];
  allergies: Allergen[];
  max_minutes: number;
  equipment: Equipment[];
  skill: Skill;
  adult_confirmed: boolean;
};

export type Macros = {
  kcal: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
  sodium_mg: number;
};

export type Recipe = {
  slug: string;
  name: string;
  cuisine: string;
  minutes: number;
  equipment: Equipment[];
  ingredients: { slug: string; grams: number }[];
  steps: string[];
  tip: string;
  photo_url: string | null;
  photo_credit: string | null;
  is_ai_draft: boolean;
};

export type PlannedRecipe = { recipe: Recipe; meals: number; macros_per_meal: Macros };

export type ShoppingItem = {
  ingredient: string;
  name: string;
  packages: {
    product_id: string;
    name: string;
    size: string;
    count: number;
    price_cents: number;
    regular_price_cents: number;
    sold_by_weight: boolean;
    has_allergen_data: boolean;
  }[];
  total_cents: number;
  leftover_grams: number;
};

export type Plan = {
  id: string | null;
  store: Store;
  store_website: string;
  price_label: string;
  meals: number;
  budget_cents: number;
  total_cents: number;
  cost_per_meal_cents: number;
  recipes: PlannedRecipe[];
  shopping_list: ShoppingItem[];
  pantry: { ingredient: string; name: string; grams: number }[];
  average_macros: Macros;
  missed: string[];
  notices: string[];
};

export type SavedPlanSummary = {
  id: string;
  saved_at: string;
  store: Store;
  budget_cents: number;
  meals: number;
  recipes: string[];
};
export type SavedThings = { plans: SavedPlanSummary[]; favorites: PlannedRecipe[] };

export type PlanResponse = {
  plan: Plan | null;
  smallest_budget_cents: number | null;
  message: string | null;
};
