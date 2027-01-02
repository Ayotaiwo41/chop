# Chop

Chop turns a grocery budget into meals. You pick a store, a budget and the foods you like, and it returns recipes and a shopping list that fits.

**Try it: [chop-opal.vercel.app](https://chop-opal.vercel.app)**

[![CI](https://github.com/Ayotaiwo41/chop/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Ayotaiwo41/chop/actions/workflows/ci.yml)

![Chop's cover: a red and cream checkerboard of food prints around the title](docs/cover.png)

## The problem

Stores sell whole packages, not the 80 grams of rice a recipe needs. A bag of rice is a bad deal for one meal and a great one for five, so the cheapest plan depends on how the recipes share ingredients. Chop treats that as an optimization problem.

| Pick what you like | Get a plan and a list |
|---|---|
| ![Food tiles, with the chosen ones stamped in red](docs/foods.png) | ![A plan with meals, a shopping list and the total](docs/plan.png) |

## How it works

```
Browser -> Next.js (Vercel) -> FastAPI (Cloud Run) -> Supabase Postgres
                                     |-> Kroger API
                                     |-> Gemini API
```

1. **Filter.** Code removes every recipe that breaks an allergy, diet, time or kitchen rule. An ingredient with unknown allergens counts as unsafe.
2. **Price.** Kroger prices are live for the store you pick and are never saved. The public site leaves Kroger out (see [Limits](#limits)). Aldi, Lidl and Publix prices are estimates from US government averages, and always say so.
3. **Plan.** A greedy planner builds a quick plan. Then an integer program (OR-Tools CP-SAT) starts from it and chooses recipes and packages together.
4. **Check.** A separate checker verifies the budget, the meal count, the amount of each ingredient and the allergens before anyone sees the plan.

Gemini has two jobs: turning a written note into food choices, and drafting recipes when few in the library fit. It suggests and code decides. Every draft goes through the same allergy rules, and its nutrition is calculated from ingredient weights and USDA data.

Signing in with Google is optional. It saves plans and favorite recipes, and the account can be deleted from the Saved page.

## Results

<!-- numbers:start -->
### Does the optimizer beat a simple approach?

200 made-up shoppers, with different budgets, meal counts, goals, variety levels, food rules and kitchens. 23 of them had a budget too small for any plan, so the table covers the other 177.

|  | Greedy | Optimizer |
| --- | --- | --- |
| Found a plan | 118 of 177 | 177 of 177 |
| Hit the protein target | 58 of 177 | 87 of 177 |
| Hit every nutrition target | 46 of 177 | 71 of 177 |
| Hit the variety target | 47 of 177 | 49 of 177 |
| Had to repeat a recipe more than usual | 26 of 177 | 59 of 177 |
| Average cost per meal, in the 35 scenarios where both hit every nutrition target | 590.8¢ | 550.4¢ |
| Median time | 2 ms | 21 ms |
| 95th percentile time | 8 ms | 152 ms |

When both found a plan (118 scenarios), the optimizer's scored higher in 81, tied in 30 and scored lower in 7. Under the same limit on repeating a recipe, greedy scored higher in 0. That is expected, because the optimizer starts from the greedy plan. The score combines cost, nutrition and variety.

Times are for planning only, without price lookups, and include every scenario. Prices are public US government averages, with 40 recipes in the library.

*Measured 2027-01-01 with `uv run python -m benchmarks.run --save`. Every scenario is in [scenarios.csv](backend/benchmarks/scenarios.csv).*

### Can the AI be trusted?

Not by itself, which is why code checks every answer. These are 41 test cases written for this project, run on `gemini-3.5-flash-lite`.

|  | Result |
| --- | --- |
| Answers in the right format on the first try | 40 of 40 |
| Ingredient IDs that really exist | 977 of 977 |
| Notes read correctly | 25 of 25 |
| Recipe drafts that passed every rule on the first try | 43 of 80 |
| First drafts that contained an allergen to avoid | 1 of 80 |
| Drafts that passed the checks but still contained one | 0 of 74 |
| First drafts missing a safe cooking temperature | 8 of 80 |
| Median time per call | 1.3 s |
| Cost per call at the paid price | $0.00179 |

The cases can miss wording nobody thought of, so passing them isn't proof that the AI is always right.

*Measured 2027-01-01 with `uv run python -m evals.run --save`.*
<!-- numbers:end -->

## Limits

- Estimated prices are national averages, so Aldi, Lidl and Publix show the same numbers. Real totals will differ.
- Allergen tags describe typical ingredients, not a brand. Always read the label.
- The recipes were drafted with AI and checked by code. They haven't been cooked and tested yet.
- Kroger often refuses requests from the hosted backend, so the public site offers only the estimated stores. Live Kroger prices work when you run Chop yourself.
- Nutrition numbers are estimates, not medical advice.

## Run it yourself

You need [uv](https://docs.astral.sh/uv/) and Node 26. Estimated plans work without any keys.

```bash
cd backend
uv sync
uv run fastapi dev app/main.py
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Then open [localhost:3000](http://localhost:3000). For live Kroger prices, AI, share links and sign-in, copy `backend/.env.example` to `backend/.env` and fill in your own keys. To show Kroger as a store, also set `NEXT_PUBLIC_LIVE_KROGER=true` in `frontend/.env.local`. Share links also need the database loaded with `uv run python -m app.db.seed`.

| Check | Command | Folder |
|---|---|---|
| Backend tests | `uv run pytest` | `backend` |
| Browser and accessibility tests (needs Chrome) | `npm run test:e2e` | `frontend` |
| Benchmark | `uv run python -m benchmarks.run --save` | `backend` |
| Gemini evals (needs a key) | `uv run python -m evals.run --save` | `backend` |
| Put new results in this page | `uv run python -m scripts.readme_numbers` | `backend` |

## Built with

Python, FastAPI, Pydantic, OR-Tools, PostgreSQL, Next.js, TypeScript, Tailwind CSS, Playwright, Docker and GitHub Actions.

The design decisions are in [SPEC.md](SPEC.md).

Name inspired by "Fall" by Davido.
