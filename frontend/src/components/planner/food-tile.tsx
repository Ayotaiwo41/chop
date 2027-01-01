import { Check, X } from "lucide-react";
import { useState } from "react";

import { FoodArt } from "@/components/art/food-art";
import { shapeFor } from "@/components/art/shapes";
import type { Food } from "@/lib/types";
import { cn } from "@/lib/utils";

export type Mark = "liked" | "disliked" | null;

type Props = { food: Food; mark: Mark; blockedBy: string | null; isWide: boolean; isTiltedLeft: boolean; onTap: () => void };

const STATE = { liked: "You like this", disliked: "You don’t want this" };

export function FoodTile({ food, mark, blockedBy, isWide, isTiltedLeft, onTap }: Props) {
  const [wasTapped, setWasTapped] = useState(false);
  const Icon = mark === "liked" ? Check : X;
  return (
    <button
      type="button"
      aria-pressed={!!mark}
      disabled={!!blockedBy}
      onClick={() => { setWasTapped(true); onTap(); }}
      className={cn(
        "relative flex h-30 flex-col items-center justify-center gap-1 rounded-md px-1.5 transition-transform duration-150 motion-safe:active:scale-95",
        isWide && "col-span-2",
        mark === "liked" ? "block-ink" : "paper",
        mark === "liked" && (isTiltedLeft ? "-rotate-2" : "rotate-[1.6deg]"),
        mark === "liked" && wasTapped && "stamp",
        mark === "disliked" && "outline-2 -outline-offset-2 outline-input outline-dashed",
        blockedBy && "cursor-not-allowed",
      )}
    >
      <FoodArt
        shape={shapeFor(food.slug, food.tab)}
        className={cn("h-16", mark !== "liked" && "text-print", (mark === "disliked" || blockedBy) && "opacity-35")}
      />
      <span className={cn("text-center text-sm leading-tight font-medium", mark === "disliked" && "line-through")}>
        {food.name}
      </span>
      {blockedBy && <span className="text-center text-xs leading-tight">{blockedBy}</span>}
      {mark && (
        <>
          <Icon aria-hidden="true" strokeWidth={3.5} className="absolute top-1.5 right-1.5 size-4" />
          <span className="sr-only">{STATE[mark]}</span>
        </>
      )}
    </button>
  );
}
