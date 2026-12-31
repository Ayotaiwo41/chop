# Chop

Grocery budgeting web app. `SPEC.md` is the source of truth for what to build and in what order. `SETUP.md` covers accounts and tools. If `LEARNING.md` exists, read it and follow it: it says how to explain and summarize.

## How to work
- One block from SPEC section 10 at a time. Don't start the next until this one's "done when" is true and Ayo has the block summary.
- Before each block, say in a few sentences what we're building and why.
- For a real design or algorithm choice, show 2 to 3 options: your default first, then say which is most optimal and why.
- If the spec turns out to be wrong, say so and propose a change. Update `SPEC.md` when a decision changes.
- Look up current docs for Next.js, Tailwind, shadcn/ui, Gemini, Kroger, Supabase and Cloud Run before using them.
- Ask before spending money, deploying, pushing to GitHub for the first time or deleting data.

## Code style
- Clean and concise, with very few comments. Clear names do the explaining.
- Python: type hints everywhere, Pydantic at the edges, `uv` for packages, `ruff` for linting.
- TypeScript: strict mode, no `any`.
- Prices are integer cents. Weights are integer grams. Never use floats for money.

## Rules that can't break
- Allergen and diet filtering happens in code, never by the model alone. Unknown means unsafe.
- Recipe macros are calculated from ingredient grams, never taken from the model.
- Estimated prices are always labeled "estimated".
- Calorie floors apply to manual overrides too.
- Body stats are never stored or logged.
- No secrets in the repo. If a key is needed, tell Ayo which `.env` line to fill in. He types it himself, never into the chat.
- No song lyrics anywhere. Credit "Fall" by Davido by title and artist only.
- Metrics in the README come from a script in this repo, with the date and the command that produced them. Never round up or invent one.

## Testing
- Write tests first for the size parser, nutrition targets, allergen filter and optimizer constraints.
- Tests never call live APIs. Use saved or fake responses.
- Every plan the optimizer returns goes through one shared checker: budget, meal count, enough of each ingredient, no allergens.
- Run tests and linting before each commit.
