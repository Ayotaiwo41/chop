import Link from "next/link";

import { FoodArt } from "@/components/art/food-art";
import { SHAPES, type ShapeName } from "@/components/art/shapes";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const NAMES = Object.keys(SHAPES) as ShapeName[];
const ROWS = 5;
const COLUMNS = 16;
const shapeAt = (row: number, column: number) => NAMES[((row * COLUMNS + column) * 7 + 3) % NAMES.length];

/** Phones put the title between rows of prints. Wider screens lay it over the middle. */
export function Cover() {
  return (
    <section className="cover">
      {Array.from({ length: ROWS }, (_, row) => (
        <div key={row} aria-hidden="true" className={cn("cover-row", row > 0 && "order-3", row > 2 && "max-md:hidden")}>
          {Array.from({ length: COLUMNS }, (_, column) => (
            <div key={column} className={cn("cover-cell", (row + column) % 2 ? "block-ink" : "bg-background text-print")}>
              <FoodArt shape={shapeAt(row, column)} className="w-[72%]" />
            </div>
          ))}
        </div>
      ))}
      <div className="cover-plate order-2">
        <p aria-hidden="true" className="font-heading text-8xl leading-none text-print [filter:url(#rough-print)] md:text-9xl">Chop</p>
        <h1 className="mt-3 max-w-[14em] text-3xl">Turn a grocery budget into meals</h1>
        <Link href="/planner" className={cn(buttonVariants({ size: "page" }), "mt-5 px-8")}>Start a plan</Link>
      </div>
    </section>
  );
}
