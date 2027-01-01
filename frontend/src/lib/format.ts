const LABELS: Record<string, string> = {
  kroger: "Kroger", aldi: "Aldi", lidl: "Lidl", publix: "Publix",
  cut: "Lose weight", bulk: "Build muscle", maintain: "Stay steady",
  high_protein: "More protein", high_fiber: "More fiber", lower_sodium: "Less sodium",
  dairy_eggs: "Dairy and eggs", beans_soy: "Beans and tofu", sauces_extras: "Sauces and extras",
  max: "Something new every time", balanced: "A bit of both", meal_prep: "Cook big batches",
  sedentary: "Mostly sitting", light: "Lightly active", moderate: "Moderately active",
  active: "Active", very_active: "Very active", unspecified: "Prefer not to say",
  gluten_free: "Gluten-free",
};

export function label(value: string): string {
  const words = value.replaceAll("_", " ").replaceAll("-", " ");
  return LABELS[value] ?? words.charAt(0).toUpperCase() + words.slice(1);
}

export const dollars = (cents: number) => `$${(cents / 100).toFixed(2)}`;
export const count = (amount: number, one: string) => `${amount} ${one}${amount === 1 ? "" : "s"}`;

export function weight(grams: number): string {
  return grams >= 1000 ? `${(grams / 1000).toFixed(1)} kg` : `${grams} g`;
}
