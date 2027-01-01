"""Writes the saved benchmark and eval results into the README, so no number is typed by hand."""

import json
from pathlib import Path

ROOT = Path(__file__).parents[2]
README = ROOT / "README.md"
START, END = "<!-- numbers:start -->", "<!-- numbers:end -->"

type Json = dict


def read(path: str) -> Json:
    return json.loads((ROOT / "backend" / path).read_text())


def table(header: tuple[str, ...], rows: list[tuple[object, ...]]) -> str:
    lines = [header, tuple("---" for _ in header), *rows]
    return "\n".join(f"| {' | '.join(map(str, line))} |" for line in lines)


def benchmark_section(found: Json) -> str:
    greedy, best = found["greedy"], found["optimizer"]
    cost = found["cost_per_meal_when_both_hit_nutrition"]
    solved, total = found["solved_by_either"], found["scenarios"]
    both = found["both_found_a_plan"]

    def counts(name: str, key: str) -> tuple[object, ...]:
        return name, f"{greedy[key]} of {solved}", f"{best[key]} of {solved}"

    rows = [
        counts("Found a plan", "found_a_plan"),
        counts("Hit the protein target", "hit_protein"),
        counts("Hit every nutrition target", "hit_every_nutrition_target"),
        counts("Hit the variety target", "hit_variety"),
        counts("Had to repeat a recipe more than usual", "needed_extra_repeats"),
        (
            f"Average cost per meal, in the {cost['scenarios']} scenarios where both hit "
            "every nutrition target",
            f"{cost['greedy_cents']}¢",
            f"{cost['optimizer_cents']}¢",
        ),
        ("Median time", f"{greedy['median_ms']} ms", f"{best['median_ms']} ms"),
        ("95th percentile time", f"{greedy['p95_ms']} ms", f"{best['p95_ms']} ms"),
    ]
    return f"""### Does the optimizer beat a simple approach?

{total} made-up shoppers, with different budgets, meal counts, goals, variety levels, food rules and kitchens. {total - solved} of them had a budget too small for any plan, so the table covers the other {solved}.

{table(("", "Greedy", "Optimizer"), rows)}

When both found a plan ({both} scenarios), the optimizer's scored higher in {found["optimizer_scored_higher"]}, tied in {found["same_score"]} and scored lower in {found["greedy_scored_higher"]}. Under the same limit on repeating a recipe, greedy scored higher in {found["greedy_scored_higher_under_the_same_repeat_limit"]}. That is expected, because the optimizer starts from the greedy plan. The score combines cost, nutrition and variety.

Times are for planning only, without price lookups, and include every scenario. Prices are {found["prices"]}, with {found["recipes_in_library"]} recipes in the library.

*Measured {found["date"]} with `{found["command"]}`. Every scenario is in [scenarios.csv](backend/benchmarks/scenarios.csv).*"""  # noqa: E501


def evals_section(found: Json) -> str:
    drafts = found["recipes_passing_all_rules_first_try"].split(" of ")[1]
    rows = [
        (
            "Answers in the right format on the first try",
            found["valid_structured_output_first_try"],
        ),
        ("Ingredient IDs that really exist", found["ids_that_exist"]),
        ("Notes read correctly", found["notes_read_correctly"]),
        (
            "Recipe drafts that passed every rule on the first try",
            found["recipes_passing_all_rules_first_try"],
        ),
        (
            "First drafts that contained an allergen to avoid",
            f"{found['allergen_leaks_from_gemini']} of {drafts}",
        ),
        (
            "Drafts that passed the checks but still contained one",
            f"{found['allergen_leaks_shown']} of {found['recipes_shown']}",
        ),
        (
            "First drafts missing a safe cooking temperature",
            f"{found['first_try_missing_safe_temperature']} of {drafts}",
        ),
        ("Median time per call", f"{found['median_seconds_per_call']} s"),
        ("Cost per call at the paid price", f"${found['paid_price_per_call_usd']}"),
    ]
    return f"""### Can the AI be trusted?

Not by itself, which is why code checks every answer. These are {found["cases"]} test cases written for this project, run on `{found["model"]}`.

{table(("", "Result"), rows)}

The cases can miss wording nobody thought of, so passing them isn't proof that the AI is always right.

*Measured {found["date"]} with `{found["command"]}`.*"""  # noqa: E501


def with_numbers(readme: str) -> str:
    before, rest = readme.split(START)
    after = rest.split(END)[1]
    sections = [
        benchmark_section(read("benchmarks/results.json")),
        evals_section(read("evals/results.json")),
    ]
    return f"{before}{START}\n{'\n\n'.join(sections)}\n{END}{after}"


if __name__ == "__main__":
    README.write_text(with_numbers(README.read_text()))
