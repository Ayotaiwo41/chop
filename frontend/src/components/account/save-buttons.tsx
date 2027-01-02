"use client";

import { Bookmark, Heart } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { Recipe } from "@/lib/types";
import { cn } from "@/lib/utils";

import { useAccount } from "./account";

export function SavePlanButton({ id }: { id: string }) {
  const { status, saved, error, isBusy, signIn, change } = useAccount();
  if (status === "off" || status === "checking") return null;
  const isSaved = !!saved?.plans.some((plan) => plan.id === id);
  return (
    <>
      {status === "out" ? (
        <Button size="page" variant="frame" onClick={signIn}>Sign in to save this plan</Button>
      ) : (
        <Button
          size="page"
          variant="frame"
          aria-pressed={isSaved}
          disabled={isBusy || !saved}
          onClick={() => void change("plans", id, !isSaved)}
        >
          <Bookmark aria-hidden="true" className={cn(isSaved && "fill-current")} />
          {isSaved ? "Plan saved" : "Save plan"}
        </Button>
      )}
      {error && <p role="alert">{error}</p>}
    </>
  );
}

export function FavoriteButton({ recipe }: { recipe: Recipe }) {
  const { status, saved, isBusy, change } = useAccount();
  if (status !== "in" || !saved || recipe.is_ai_draft) return null;
  const isFavorite = saved.favorites.some((item) => item.recipe.slug === recipe.slug);
  return (
    <button
      type="button"
      aria-pressed={isFavorite}
      aria-label={`Favorite ${recipe.name}`}
      disabled={isBusy}
      onClick={() => void change("recipes", recipe.slug, !isFavorite)}
      className="-mt-1 -mr-2 inline-flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-md text-print disabled:cursor-wait"
    >
      <Heart aria-hidden="true" strokeWidth={2.5} className={cn("size-6", isFavorite && "fill-current")} />
    </button>
  );
}
