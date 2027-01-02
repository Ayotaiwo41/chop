import type { Metadata } from "next";

import { HAS_KROGER } from "@/lib/types";

export const metadata: Metadata = { title: "About" };

const SECTIONS: { title: string; id?: string; text: string[] }[] = [
  {
    title: "How it works",
    text: [
      "Chop removes every recipe that doesn’t fit your allergies, diet, time or kitchen. Then it searches for the mix of recipes and whole packages that fits your budget, so one bag of rice can cover several meals.",
      "Every plan is checked again before you see it: the total, the number of meals, enough of each ingredient, and no allergens.",
    ],
  },
  {
    title: "Where the prices come from",
    text: [
      "Aldi, Lidl and Publix prices are estimates from US government averages, so all three show the same numbers. Your real total will be different.",
      HAS_KROGER
        ? "Kroger prices are live from the store you pick. Chop looks them up for each plan and doesn’t save them. Sometimes Kroger doesn’t let Chop look them up, and Chop tells you when that happens."
        : "Chop can also plan with live Kroger prices, but this website doesn’t offer them because Kroger often blocks its server.",
    ],
  },
  {
    title: "Calories and protein",
    text: [
      "These are added up from the weight of each ingredient, using USDA nutrition data. They are estimates, not medical advice.",
    ],
  },
  {
    title: "What the AI does",
    text: [
      "If you’re 18 or older, you can write a note about what you like, and Google’s Gemini turns it into choices. When few recipes fit, Gemini can also draft new ones. Code checks each draft, and the plan marks it as an AI draft that nobody has cooked yet.",
      "The AI never decides what’s safe to eat.",
    ],
  },
  {
    title: "If you have an allergy",
    text: [
      "Always read the package label. Chop uses typical ingredients and can’t see every recipe change or cross-contact warning.",
    ],
  },
  {
    title: "What Chop keeps",
    id: "privacy",
    text: [
      "To make share links work, Chop saves a plan’s recipes, budget, number of meals, store, diets and allergies. Anyone with the link can open the plan. Your height, weight, age and calorie target are never saved.",
      "You don’t need an account. If you sign in, Supabase, the service that stores Chop’s data, keeps your name, email address and profile picture from Google. Chop also keeps a list of the plans and recipes you save, so those plans’ diets and allergies are linked to you. Your sign-in stays in this browser until you sign out.",
      "You can delete your account on the Saved page. That removes your details, your list and your favorites right away.",
    ],
  },
];

export default function AboutPage() {
  return (
    <main className="bound-page">
      <h1 className="text-4xl md:text-5xl">About Chop</h1>
      <p className="mt-4 max-w-prose text-lg">
        Chop is named after “Fall” by Davido. In Nigerian Pidgin, “chop” means “eat.”
      </p>
      {SECTIONS.map(({ title, text, id }) => (
        <section key={title} id={id} className="mt-10 max-w-prose">
          <h2 className="text-2xl">{title}</h2>
          {text.map((paragraph) => <p key={paragraph} className="mt-2">{paragraph}</p>)}
        </section>
      ))}
      <p className="mt-10 max-w-prose border-t pt-6 text-muted-foreground">
        Chop is a student project by Ayomide Taiwo. It isn’t connected to any store.{" "}
        <a href="https://github.com/Ayotaiwo41/chop" className="font-semibold text-foreground underline underline-offset-4">
          See the code on GitHub
        </a>
        .
      </p>
    </main>
  );
}
