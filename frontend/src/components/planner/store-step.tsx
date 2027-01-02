import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { errorText, findStores } from "@/lib/api";
import { label } from "@/lib/format";
import { HAS_KROGER, STORES, type StoreLocation } from "@/lib/types";
import { cn } from "@/lib/utils";

import { Choice, Field, Problem, Question } from "./fields";
import type { StepProps } from "./planner";

export function StoreStep({ draft, update }: StepProps) {
  const [found, setFound] = useState<StoreLocation[] | null>(draft.location && [draft.location]);
  const [error, setError] = useState<string | null>(null);
  const [isSearching, setIsSearching] = useState(false);

  const results = useRef<HTMLDivElement>(null);
  const isFresh = useRef(false);

  useEffect(() => {
    if (!isFresh.current || !found?.length) return;
    isFresh.current = false;
    results.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [found]);

  async function search() {
    if (!/^\d{5}$/.test(draft.zip)) return setError("Enter a 5-digit ZIP code.");
    setIsSearching(true);
    setError(null);
    try {
      const stores = await findStores(draft.zip);
      isFresh.current = true;
      setFound(stores);
      update({ location: null });
      if (!stores.length) setError("No Kroger stores near that ZIP code. Try another one or a different store.");
    } catch (problem) {
      setError(errorText(problem));
    } finally {
      setIsSearching(false);
    }
  }

  return (
    <>
      <Question title="Pick a store" isTitleHidden>
        <div className={cn("grid gap-2", HAS_KROGER ? "sm:grid-cols-2" : "sm:grid-cols-3")}>
          {STORES.map((store) => (
            <Choice
              key={store}
              name="store"
              checked={draft.store === store}
              onChange={() => update({ store })}
              detail={store === "kroger" ? "Live prices from your store" : "Estimated prices from national averages"}
            >
              {label(store)}
            </Choice>
          ))}
        </div>
      </Question>

      {draft.store === "kroger" && (
        <Question title="Find your Kroger">
          <div className="flex max-w-sm items-end gap-2">
            <Field
              label="ZIP code"
              className="flex-1"
              inputMode="numeric"
              autoComplete="postal-code"
              maxLength={5}
              value={draft.zip}
              onChange={(event) => update({ zip: event.target.value.replace(/\D/g, "") })}
              onKeyDown={(event) => {
                if (event.key !== "Enter") return;
                event.preventDefault();
                void search();
              }}
            />
            <Button size="page" variant="frame" disabled={isSearching} onClick={search}>
              {isSearching ? "Looking…" : "Find stores"}
            </Button>
          </div>
          {error && <div className="mt-4"><Problem>{error}</Problem></div>}
          {!!found?.length && (
            <div ref={results} className="mt-4 grid gap-2 sm:grid-cols-2">
              {found.map((place) => (
                <Choice
                  key={place.id}
                  name="location"
                  checked={draft.location?.id === place.id}
                  onChange={() => update({ location: place })}
                  detail={`${place.address}, ${place.city}, ${place.state}`}
                >
                  {place.name}
                </Choice>
              ))}
            </div>
          )}
        </Question>
      )}
    </>
  );
}
