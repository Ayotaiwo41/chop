import Link from "next/link";

import { FoodArt } from "@/components/art/food-art";
import type { ShapeName } from "@/components/art/shapes";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const COVER: { shape: ShapeName; className?: string }[] = [
  { shape: "citrus" },
  { shape: "fish", className: "col-span-2" },
  { shape: "pepper", className: "row-span-2" },
  { shape: "eggs" },
  { shape: "plantain" },
  { shape: "rice", className: "col-span-2" },
];

export default function Home() {
  return (
    <main className="bound-page grid items-center gap-10 md:grid-cols-2">
      <div>
        <h1 className="text-5xl md:text-6xl">Turn a grocery budget into meals</h1>
        <p className="mt-4 max-w-prose text-lg text-muted-foreground">
          Tell Chop your store, your budget and what you like. It picks the recipes and the exact packages to buy, and stays
          under budget.
        </p>
        <Link href="/planner" className={cn(buttonVariants({ size: "page" }), "mt-6 px-8")}>
          Start a plan
        </Link>
      </div>
      <div aria-hidden="true" className="grid auto-rows-[7.5rem] grid-cols-3 gap-2">
        {COVER.map(({ shape, className }) => (
          <div key={shape} className={cn("block-ink flex items-center justify-center rounded-md", className)}>
            <FoodArt shape={shape} className="h-24" />
          </div>
        ))}
      </div>
    </main>
  );
}
