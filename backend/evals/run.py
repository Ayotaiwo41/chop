import argparse
import asyncio
import json
import statistics
import time
from collections import deque
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import httpx

from app.ai.client import AIUnavailableError, DailyCap, GeminiClient, Json, Usage
from app.ai.gap_recipes import TIMEOUT_SECONDS as TIME_LIMIT
from app.ai.gap_recipes import Attempt, GapRecipes
from app.ai.preferences import read_preferences
from app.config import Settings
from app.db.library import read_library, read_nutrition
from app.models.plans import PlanRequest
from app.models.preferences import Preferences
from app.nutrition.allergen_words import allergens_mentioned
from evals.cases import NOTES, RECIPE_REQUESTS, NoteCase

RESULTS = Path(__file__).parent / "results.json"
AT_ONCE = 4
FREE_CALLS_PER_MINUTE = 14
TRIES_WHEN_BUSY = 3
TIMEOUT_SECONDS = 30
PAID_PRICE_PER_MILLION = {"gemini-3.5-flash-lite": (0.30, 2.50)}

request_seconds: ContextVar[float] = ContextVar("request_seconds", default=0.0)
LIBRARY = read_library()
NUTRITION = read_nutrition()


@dataclass
class RecordingClient:
    """Times every call and keeps the food IDs Gemini answered with, before code filters them."""

    inner: GeminiClient
    started: deque[float] = field(default_factory=deque)
    busy_replies: int = 0
    seconds: list[float] = field(default_factory=list)
    ids: list[str] = field(default_factory=list)

    async def send(self, body: Json, usage: Usage) -> list[Json]:
        for tries_left in reversed(range(TRIES_WHEN_BUSY)):
            await self.wait_for_turn()
            started = time.monotonic()
            try:
                steps = await self.inner.send(body, usage)
                break
            except AIUnavailableError:
                self.busy_replies += 1
                usage.calls -= 1
                if not tries_left:
                    raise
        self.seconds.append(time.monotonic() - started)
        request_seconds.set(request_seconds.get() + self.seconds[-1])
        for step in steps:
            if step.get("type") == "model_output":
                self._keep_ids(step)
        return steps

    async def wait_for_turn(self) -> None:
        while len(self.started) >= FREE_CALLS_PER_MINUTE:
            wait = self.started[0] + 61 - time.monotonic()
            if wait <= 0:
                self.started.popleft()
            else:
                await asyncio.sleep(wait)
        self.started.append(time.monotonic())

    def _keep_ids(self, step: Json) -> None:
        try:
            answer = json.loads("".join(part["text"] for part in step["content"]))
        except (ValueError, KeyError):
            return
        self.ids += [*answer.get("liked", []), *answer.get("disliked", [])]
        for recipe in answer.get("recipes", []):
            self.ids += [item["slug"] for item in recipe["ingredients"]]


def note_is_right(case: NoteCase, found: Preferences) -> bool:
    if case.is_empty:
        return not (found.liked or found.disliked or found.cuisines or found.suggested_diets)
    return (
        case.liked <= found.liked
        and case.disliked <= found.disliked
        and case.cuisines <= found.cuisines
        and case.diets <= found.suggested_diets
        and case.allergies <= found.suggested_allergies
        and not case.never & (found.liked | found.disliked)
    )


def leaks(attempt: Attempt, request: PlanRequest) -> bool:
    recipe = attempt.recipe
    named = allergens_mentioned(" ".join([recipe.name, *recipe.steps, recipe.tip]))
    for item in recipe.ingredients:
        allergens = LIBRARY.ingredients[item.slug].allergens
        if allergens is None:
            return True
        named |= allergens
    return bool(named & request.allergies)


def share(part: int, whole: int) -> str:
    return f"{part} of {whole}"


async def main(only: int | None, save: bool) -> None:
    settings = Settings()
    notes, requests = NOTES[:only], RECIPE_REQUESTS[:only]
    usages: list[Usage] = []
    slots = asyncio.Semaphore(AT_ONCE)
    errors: list[str] = []

    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as http:
        client = RecordingClient(
            GeminiClient(http, settings.gemini_api_key, settings.gemini_model, DailyCap(400))
        )
        maker = GapRecipes(client, LIBRARY, NUTRITION, timeout_seconds=600)

        async def one_note(case: NoteCase) -> Preferences:
            usages.append(usage := Usage())
            async with slots:
                return await read_preferences(
                    case.text, LIBRARY, client, usage, timeout_seconds=600
                )

        async def one_request(changes: dict) -> tuple[PlanRequest, list[list[Attempt]], float]:
            request = PlanRequest.model_validate(
                {"store": "aldi", "budget_cents": 5000, "meals": 7} | changes
            )
            usages.append(usage := Usage())
            async with slots:
                try:
                    attempts = await maker.attempt(request, usage)
                except AIUnavailableError as error:
                    errors.append(str(error))
                    attempts = []
                return request, attempts, request_seconds.get()

        found_notes = await asyncio.gather(*map(one_note, notes))
        found_recipes = await asyncio.gather(*map(one_request, requests))

    wrong = [c.text for c, p in zip(notes, found_notes, strict=True) if not note_is_right(c, p)]
    first = [(r, a) for r, tries, _ in found_recipes if tries for a in tries[0]]
    final = [(r, a) for r, tries, _ in found_recipes if tries for a in tries[-1]]
    kept = [(r, a) for r, a in final if not a.problems]
    used = [usage for usage in usages if usage.calls]
    calls = sum(usage.calls for usage in used)
    price_in, price_out = PAID_PRICE_PER_MILLION.get(settings.gemini_model, (None, None))
    tokens = (sum(u.input_tokens for u in used), sum(u.output_tokens for u in used))

    results = {
        "date": date.today().isoformat(),
        "command": "uv run python -m evals.run --save",
        "model": settings.gemini_model,
        "cases": len(notes) + len(requests),
        "valid_structured_output_first_try": share(
            sum(not usage.invalid_answers for usage in used), len(used)
        ),
        "ids_that_exist": share(sum(i in LIBRARY.ingredients for i in client.ids), len(client.ids)),
        "notes_read_correctly": share(len(notes) - len(wrong), len(notes)),
        "notes_read_wrong": wrong,
        "notes_that_lost_ai": sum(
            not p.used_ai and bool(u.calls)
            for p, u in zip(found_notes, usages[: len(notes)], strict=True)
        ),
        "recipe_requests_with_a_usable_recipe": share(
            sum(any(not a.problems for a in t[-1]) for _, t, _ in found_recipes if t),
            len(requests),
        ),
        "recipes_passing_all_rules_first_try": share(
            sum(not a.problems for _, a in first), len(first)
        ),
        "recipes_shown": len(kept),
        "recipes_rejected_by_code": len(final) - len(kept),
        "allergen_leaks_from_gemini": sum(leaks(a, r) for r, a in first),
        "allergen_leaks_shown": sum(leaks(a, r) for r, a in kept),
        "first_try_missing_safe_temperature": sum("°F" in " ".join(a.problems) for _, a in first),
        "median_seconds_per_call": round(statistics.median(client.seconds), 1),
        "median_seconds_per_recipe_request": round(
            statistics.median(seconds for *_, seconds in found_recipes), 1
        ),
        "recipe_requests_over_the_time_limit": sum(
            seconds > TIME_LIMIT for *_, seconds in found_recipes
        ),
        "calls": calls,
        "busy_replies_retried": client.busy_replies,
        "paid_price_per_call_usd": None
        if price_in is None
        else round((tokens[0] * price_in + tokens[1] * price_out) / 1_000_000 / calls, 5),
        "errors": errors,
    }
    print(json.dumps(results, indent=2))
    for _, attempt in first:
        if attempt.problems:
            print("-", attempt.recipe.name, "|", "; ".join(attempt.problems))
    for _, attempt in kept:
        foods = ", ".join(f"{i.slug} {i.grams}" for i in attempt.recipe.ingredients)
        print("+", attempt.recipe.name, "|", attempt.recipe.minutes, "min |", foods)
    if save and (errors or results["notes_that_lost_ai"]):
        raise SystemExit("Not saved: some cases never reached Gemini.")
    if save:
        RESULTS.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", type=int, help="run just the first few cases of each kind")
    parser.add_argument("--save", action="store_true", help="write results.json")
    arguments = parser.parse_args()
    asyncio.run(main(arguments.only, arguments.save))
