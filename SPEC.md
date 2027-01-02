# Chop spec

Chop turns a grocery budget into meals. You pick a store, a goal, the foods you like and a budget. Chop picks what to buy, stays under budget, and gives you recipes that use it up.

Built for students, gym-goers, young professionals and families. Written December 28, 2026.

## 1. What launches, and what waits

| Launch | If time allows | After launch |
|---|---|---|
| Cookbook cover with a sample plan | Google sign-in | Send to Kroger cart (each shopper signs in to Kroger) |
| Step-by-step planner, guest mode | Saved plans and favorite recipes | Instacart links, once the production key is approved |
| Live Kroger prices, estimates for Aldi, Lidl, Publix | | Real price sources for the other three stores |
| Optimizer plus greedy baseline and benchmark | | |
| Recipe library plus Gemini for gaps | | |
| Shopping list, macros, cooking steps, copy list | | |
| Light and dark mode, About page | | |
| pytest, Playwright, GitHub Actions, Docker, live link | | |

Until accounts exist, a refresh reopens the plan from its link and looks prices up again, because Kroger prices can't be saved, not even in the browser. Form choices stay in the tab's storage. Body stats stay in memory only.

## 2. How a person uses it

1. **Cover.** Block-print cookbook cover, a checkerboard of food prints with the title in the middle, one button ("Start a plan"), and a real sample plan below it. The sample is a saved Aldi plan with its date and "estimated" label, because Kroger prices can't be saved.
2. **Store.** Kroger (by ZIP code), Aldi, Lidl or Publix. Kroger shows only where `NEXT_PUBLIC_LIVE_KROGER=true`, which is off on the public site.
3. **Goal.** Cut, bulk, maintain or a nutrient focus (high protein, high fiber, lower sodium). Meals per day, default 3. Body stats are optional.
4. **Foods.** Ingredient tiles with category tabs, cuisines, diets, allergies and a free-text box.
5. **Kitchen.** Maximum cooking time, equipment (microwave, stovetop, oven, air fryer) and skill level.
6. **Budget.** Budget for the trip, number of meals and variety level.
7. **Plan.** Recipes, shopping list with totals, macros per meal, cooking steps, copy-list button, and store link.

**One meal means one person eating once.** Three dinners for a family of four is 12 meals. Say this next to the field.

## 3. Rules the plan must follow

**Budget**
- Whole packages count at full shelf price, so the total matches the receipt before tax. Say "before tax".
- Also show cost per meal, and what's left over from each package.
- Pantry basics are assumed and listed separately: oil, salt, pepper, sugar, flour, common dried spices, stock cubes. They still count toward macros, and they still go through the allergen filter: flour contains wheat, and some stock cubes contain wheat, soy or milk.

**Variety**, for `M` meals

| Level | Target number of recipes | For 10 meals |
|---|---|---|
| Meal prep | `ceil(M / 4)` | 3 |
| Balanced | `ceil(M / 2)` | 5 |
| Max variety | `M` | 10 |

**When not everything fits**
1. Budget and number of meals never give.
2. Variety gives first, then protein and calories.
3. The plan says plainly what was missed, for example "4 recipes instead of 5".
4. If even the cheapest plan is over budget, show the smallest budget that works.

**Allergies**
- Code removes any recipe or product containing the allergen, using allergen tags in our database. Gemini never makes this decision.
- Cover the nine major US allergens: milk, eggs, fish, shellfish, tree nuts, peanuts, wheat, soy, sesame.
- Every plan with an allergy set shows: "Check the package label. Chop can't see every ingredient or cross-contact warning."
- An ingredient with unknown allergen data counts as unsafe.
- Halal and kosher are matched on ingredients only. Say that certification isn't checked.

## 4. Nutrition targets

All math happens in code. Defaults live in one config file.

- **Resting calories (Mifflin-St Jeor):** `10 x kg + 6.25 x cm - 5 x age`, then `+5` for men or `-161` for women. For "prefer not to say", use the midpoint, `-78`.
- **Activity:** 1.2, 1.375, 1.55, 1.725 or 1.9.
- **Goal:** cut = 15% below maintenance, maintain = maintenance, bulk = 10% above.
- **Protein per kg:** cut 1.8 g, bulk and high protein 1.6 g, everything else 1.2 g.
- **High fiber focus:** at least 14 g per 1,000 calories.
- **Lower sodium focus:** at most 2,300 mg a day.
- **Without body stats:** start from a typical 2,000-calorie day and 70 kg.
- **Per meal:** daily target divided by meals per day.

**Safety**
- Floors: 1,200 calories a day for women, 1,500 for men and for "prefer not to say". They apply to manual overrides too.
- No cut goal when BMI is under 18.5, and manual overrides can't go below maintenance.
- The calculator is for ages 18 and up. Under 18, skip it and don't offer the cut goal.
- Pregnant or breastfeeding: skip the calculator and suggest asking a clinician.
- When the calculator is skipped, manual overrides are skipped too.
- `/plans` rejects any target under 1,200 calories a day.
- Show "Estimates, not medical advice" beside the targets.
- Body stats stay in the browser and are sent only to compute targets. Never store or log them.

Nutrition facts come from USDA FoodData Central, per 100 g, and are saved in our database. Recipe macros are always calculated from ingredient grams, never taken from Gemini.

## 5. Stores and prices

Every store implements the same interface, so a real source can replace an estimate without touching the rest of the app.

```python
class StoreAdapter(Protocol):
    store: StoreName
    is_estimate: bool
    website: str
    async def find_locations(self, zip_code: str) -> list[StoreLocation]: ...
    async def get_prices(self, location_id: str, ingredients: Sequence[Ingredient]) -> list[PricedProduct]: ...
```

**KrogerAdapter (live)**
- Client-credentials token, Locations by ZIP, Products by search term and `filter.locationId`. Prices only come back when a location is set.
- Limits: 10,000 product calls and 1,600 location calls a day.
- **Live only.** Kroger's [acceptable use rules](https://developer.kroger.com/documentation/public/getting-started/acceptable-use) prohibit building a database of its data, changing its product data, and comparing its prices with other retailers. Its [terms](https://developer.kroger.com/terms) prohibit keeping copies longer than the cache header allows, and its responses had no cache header (checked December 31, 2026). So prices are fetched for each plan, held in memory while the plan is built, and never saved or logged.
- Fetch only what candidate recipes need. At about 70 calls a plan, the daily limit covers about 140 plans.
- Show product names and prices exactly as Kroger returns them.
- Use the promo price when there is one, and show the regular price too.
- Package size arrives as text ("16 oz", "1 gal", "6 ct"). Parsing it into grams is the riskiest small task here. Write tests first. For items sold by count, use USDA portion weights. Skip products that can't be parsed. Each ingredient has a usable share, so peels and the liquid in cans don't count as food. Produce shares use the lower of our estimate and the [FAO refuse table](https://www.fao.org/4/x5557e/x5557e0k.htm). Still unverified: canned foods, garlic, ginger, potato, sweet potato, mushrooms, cucumber, and the weights of items sold by count.
- Term search is fuzzy. Each ingredient gets a search term plus words that must and must not appear, so "rice" doesn't return rice cereal. It also gets a list of aisles, so "cucumber" doesn't return cucumber-scented wipes.
- Skip a product when Kroger says it contains an allergen the ingredient isn't tagged with. Keep "may contain" warnings and missing allergen data with the product.

**EstimatedAdapter (Aldi, Lidl, Publix)**
- Prices come from public US government averages, never from Kroger, and are always labeled "estimated".
- Never show them beside Kroger prices, and never suggest that one store is cheaper than another.
- Use the latest [BLS average price](https://www.bls.gov/cpi/factsheets/average-prices.htm) where one exists. Otherwise use [USDA Purchase to Plate](https://www.ers.usda.gov/data-products/purchase-to-plate) 2017-18 prices, adjusted by the grocery price index. USDA prices are for cooked food, so protein before and after cooking converts them to raw weight.
- These are national averages, so all three stores show the same prices. Package sizes are typical ones we chose.
- Some ingredients have no public price and borrow a similar food's. `price_sources.json` marks each as a stand-in.
- Refresh with `uv run python -m scripts.fetch_public_prices <USDA price CSV>`.
- Keep the source and date with every price.

**Missing items.** If a store has no priced product for a required ingredient, try its listed substitute (habanero for Scotch bonnet), then drop the recipe for that store and log it. Check plantain, gizzards, parboiled rice and Scotch bonnet early, because the Nigerian recipes depend on them.

**Store button at launch.** Copies the list and opens the store's site, for all four stores.

## 6. Optimizer

An integer program solved with OR-Tools CP-SAT, compared with a greedy baseline.

**Decides:** `y[r]` = meals cooked of recipe `r`; `z[r]` = whether `r` is used; `x[p]` = packages bought of product `p`.

**Always true**
- `sum(y) = M`
- `sum(price[p] * x[p]) <= budget`
- For each ingredient, grams bought >= grams needed
- `z[r] <= y[r] <= M * z[r]`, and `sum(z) <=` the variety target
- `y[r] <=` the repeat limit, which is twice an even share: `2 * ceil(M / variety target)`. Without it, a real 21-meal plan came back with 12 meat pies. It rises when too few recipes pass the filters, and it's dropped if nothing fits the budget otherwise.

**Maximizes**
```
  W_LIKE * liked foods
- total cost
- W_NUTRITION * (protein short + calories outside +/-10%)
- W_VARIETY   * (recipes short of the variety target)
```
`W_NUTRITION` is set well above `W_VARIETY`, so variety gives first. Checked on real prices on January 1, 2027: a liked food is worth $0.50 a meal (up to 3 per meal), a missing recipe costs $8, and missing one whole meal's worth of a nutrient costs $40. A liked cuisine counts as a liked food. Fiber and sodium goals are penalized the same way.

**Use this version, not strict stages.** Both were tested on made-up data (100 recipes, 120 ingredients, 2 CPU cores):
- Requiring every target and then relaxing them one at a time was too slow. Some cases found no plan in 8 seconds.
- One model with penalties, a 3-second limit and the greedy plan as a starting hint found a plan in all 99 solvable cases out of 108. It scored higher than greedy in 76 of the 78 cases where both found a plan.

Those numbers only show the design works. **They are not resume numbers.**

**Steps**
1. Filter recipes by diet, allergy, time, equipment, skill and available prices.
2. Run greedy. It takes milliseconds.
3. Run CP-SAT with the greedy hint and a 3-second limit.
4. Check both plans with the shared checker, then return whichever scores higher. In the test, greedy won once.
5. If neither finds a plan, try again without the repeat limit, then solve for the smallest workable budget.

When the 3-second limit is reached, the plan is good but not proven best, so the same request can return slightly different plans.

**Benchmark (`backend/benchmarks/run.py`).** At least 200 scenarios across budgets, meal counts, goals and variety levels, on the public government prices, because Kroger prices can't be saved. Report for both methods:
- Share of scenarios with a valid plan
- Average cost per meal, on scenarios where both hit the same nutrition targets
- Share that hit protein, and share that hit the variety target
- Median and 95th-percentile time

Commit the summary and the public prices, so anyone can rerun it. Scenarios are drawn with a fixed seed, both methods get the app's second try without the repeat limit, and impossible budgets are counted. `scripts/readme_numbers.py` copies the results into the README, and a test fails if they differ.

## 7. Recipes

**Library, about 100.** The first 40 were drafted with Claude, because the Gemini key comes later. Every recipe is checked by code, then reviewed by Ayo. Get 40 right for launch, then grow.

| Group | Goal | Must include |
|---|---|---|
| Nigerian | 20 | Jollof rice, gizdodo, meat pie, rice and stew |
| High fiber | 20 | High fiber chicken wrap |
| Curries and rice | 10 | Curry chicken and rice |
| Burgers | 12 | Beef, chicken, turkey and bean |
| Pizzas | 12 | Flatbread, sheet pan and air fryer versions |
| High-protein bowls | 10 | |
| Quick and dorm-friendly | 16 | At least 8 that need only a microwave |

Ayo reviews every Nigerian recipe himself. Gemini is most likely to get those subtly wrong.

Each recipe has: name, cuisine, meal type, minutes, equipment, skill level, servings, ingredients in grams per serving linked to our ingredient table, steps, diet tags, a handwritten-style tip and a photo with credit.

**Gemini at runtime**

| Job | When | Output |
|---|---|---|
| Read the free-text box | If filled in and the person confirmed they're 18 or older | Structured likes, dislikes and diets |
| Create gap recipes | Fewer than 15 library recipes pass the filters, same 18+ rule | Up to 5 recipes in the same shape as the library |

- **Tools it can call:** `search_ingredients`, `get_nutrition`, `get_price`. It must use ingredient IDs from our database, and code rejects any it invents. `get_price` uses the public government prices, because Kroger data can't be passed to Google. Tools only return ingredients that passed the allergy and diet filter.
- **Structured output:** Pydantic models are the contract. Validate every response, retry once with the error, then fall back to the library.
- **Free text is untrusted.** Treat it as food preferences only. It can't change the rules, and a diet or allergy it mentions is shown for confirmation.
- **Allergies stay with us.** Google's [free tier](https://ai.google.dev/gemini-api/terms) may use prompts to improve its products and have people read them. So code finds allergy wording, removes that part before anything is sent, and suggests the allergies itself. In a sentence that mentions an allergy, only earlier parts that clearly state a like or dislike and name no allergen are sent. Anything unclear is held back. Requests are sent with storage turned off. Gap recipe requests list the allowed foods and never say why. The box should say "Notes are processed by Google. Leave out personal details."
- **18 and older.** Google's terms don't allow apps aimed at under-18s. The AI parts stay off until someone confirms they're 18 or older. Without that, the library and optimizer still work.
- **After Gemini, code checks:** allergens, grams in a sensible range, macros recalculated, equipment and time respected, and safe temperatures in the steps (165°F for poultry, 160°F for ground meat).
- **Model ID in an environment variable.** Default `gemini-3.5-flash-lite`, checked January 1, 2027: free tier, stable, 15 requests a minute. Gemini Helium and 3.8 Flash timed out on the free tier that day.
- **Called over plain HTTP,** not Google's SDK, which hid failures behind silent retries.
- **Cost guard:** daily call cap (200 per instance), cached results for identical requests, library only once the cap is hit, Gemini is busy or 30 seconds pass.
- **Drafts are labeled.** A plan using one says nobody has cooked it. The draft is saved with the plan so shared links work.

**Evals (`backend/evals/`), about 40 cases.** Report:
- Valid structured output rate
- Ingredients matched to real IDs
- Allergen leaks, which must be 0
- Time, equipment and diet rules followed
- Safe cooking temperature present when raw meat is used
- Median latency and cost per call

Run them by hand or on a manual GitHub Action, not on every push.

**Browser tests (`frontend/e2e/`).** Playwright clicks through a production build at laptop and phone sizes on every pull request. The backend is faked with saved responses, and a test fails if the page contacts anything else. Axe checks accessibility on every page in light and dark mode. It uses the Chrome already installed, so there is no browser to download: `npm run test:e2e`.

## 8. Architecture

```
Browser -> Next.js (Vercel) -> FastAPI (Cloud Run) -> Supabase Postgres
                                     |-> Kroger API
                                     |-> Gemini API
```

```
chop/
  frontend/   Next.js, TypeScript, Tailwind, shadcn/ui, Playwright tests
  backend/
    app/      api/ models/ stores/ optimizer/ nutrition/ ai/ db/
    data/     ingredients and recipes as JSON, loaded into Postgres
    benchmarks/  evals/  tests/
    Dockerfile
  .github/workflows/ci.yml
```

**Tables:** `ingredients` (nutrition, allergens, diet flags, tab, search rules, substitute), `recipes`, `recipe_ingredients`, `recipe_steps`, `plans` and `plan_recipes` (recipes, AI drafts, meal counts, budget, store, diets and allergies, but no products, prices, calorie targets or body stats). `saved_plans` and `favorite_recipes` link a signed-in person to plans and library recipes, and are deleted with the account.

**Endpoints**

| Method | Path | Does |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/stores?zip=` | Nearby stores |
| GET | `/ingredients` | Tiles by category with allergens and diets, plus cuisines |
| POST | `/targets` | Calories and protein from body stats |
| POST | `/preferences/parse` | Free text to structured preferences |
| POST | `/plans` | Builds a plan |
| GET | `/plans/{id}` | Loads a shared plan, looks prices up again and picks the cheapest packages for the same recipes |
| GET | `/me/saved` | A signed-in person's plans and favorites |
| PUT, DELETE | `/me/plans/{id}`, `/me/recipes/{slug}` | Saves or removes a plan or favorite |
| DELETE | `/me` | Deletes the account and everything linked to it |

**Accounts**
- Optional. Everything except saving works without one.
- Supabase Auth handles Google sign-in and keeps the name, email and picture. The browser uses it only to sign in, and never reads the database.
- The browser sends a signed token to FastAPI, which checks the signature with Supabase's public key, plus the project, audience and expiry. The user ID comes only from that token.
- AI drafts can't be favorites, because nobody has cooked them and they aren't in the library.
- The site hides sign-in until `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` are set. The backend needs `SUPABASE_URL`. None of these is a secret.

**Protection, since the link is public**
- Rate limit per IP address, strictest on `/plans` and `/preferences/parse`: 10 each per 10 minutes. Everyone together gets 120 plans a day, because Kroger allows 10,000 calls a day and a plan uses about 75. Counts are kept in memory, so they reset when the backend restarts.
- Cloud Run: at most 1 instance, so the in-memory limits hold, plus a $5 budget alert. An alert only warns. The instance limit is what holds spending down. Before upgrading from the free trial (about April 1, 2027), add a $5 Cloud Run spend cap, which pauses the service.
- Only the Vercel site can call the backend from a browser.
- Live at https://chop-opal.vercel.app since January 1, 2027. Vercel redeploys when `main` changes. The backend is deployed with `gcloud run deploy chop-backend --source backend --region us-central1 --project chop-web`.
- Kroger's security filter refuses some Cloud Run instances with a 403 and accepts others. The public site leaves Kroger out for that reason. Where it's on and refused, Chop points people to the estimated stores. Don't work around the filter: ask Kroger for access.
- Row-level security on every Supabase table. The browser never gets the service key.
- Shared plan links use random IDs and contain no body stats.
- Secrets live in `.env` files locally and in the hosts' secret settings when deployed. Never in the repo.

## 9. Design

**Idea:** a well-used community cookbook, printed in one bold red ink. The lead reference is the red block-print cover. Draw original shapes and don't copy that cover.

**Signature moves**
- **Print to select.** Ingredient tiles are cream with a red cut-out shape. Tapping one "prints" it: solid red tile, cream shape, slight tilt, like a block stamp.
- **Comb binding.** Planner steps are cookbook pages with a binding edge, on the left on desktop and on top on phones.
- **Handwritten tips.** Each recipe has one margin note in the handwriting font. Use it nowhere else.

| Use | Light | Dark |
|---|---|---|
| Page | `#F6EDDA` | `#1D1210` |
| Tile or card | `#EADCC0` | `#2C1C19` |
| Text | `#2A1816` | `#F3E6CC` |
| Quiet text | `#6B4F47` | `#C4AC97` |
| Buttons (cream text) | `#7D1D2B` burgundy | `#9E2A38` |
| Printed tile (cream shape) | `#A8242F` block red | `#A8242F` |
| Highlight | `#D29A2A` mustard, dark text on top | `#E0AE45` |
| Small accents | `#A8481A` orange | `#E98A55` |

Mustard on cream is too faint for text, so use it for shapes and fills only.

**Fonts (Google Fonts):** Young Serif for headings, Libre Franklin for body text and numbers, Reenie Beanie for recipe notes.

**Look chosen January 1, 2027:** "Block print", out of three mockups. Tiles come in mixed sizes, packed like carved blocks.

**Ingredient art:** one-color SVG cut-outs, chunky, slightly uneven edges, same visual weight. About 50 shapes cover every tile, so similar foods share one, with a category shape as the fallback. Allergies and diets come before the tiles, and a tile that conflicts says why and can't be picked.

**Photos:** free stock photos on recipe cards only, with credit.

**Motion:** the stamp on select, a page turn between steps, and totals that count up. Turn all of it off when the device asks for reduced motion.

**Dark mode:** follows the device until someone uses the switch, then remembers their choice.

**Everywhere:** phone and desktop designed together, visible keyboard focus, 44 px touch targets, and selected tiles marked by more than color.

**Logo:** Ayo is designing it. Set "Chop" in Young Serif until `frontend/public/logo.svg` exists.

**Name credit**
- About page: 'Chop is named after "Fall" by Davido. In Nigerian Pidgin, "chop" means "eat."'
- Footer: 'Name inspired by "Fall" by Davido.'
- Don't quote the lyrics anywhere.

## 10. Build order

Each block ends with working code, passing tests, a commit and a summary (see `LEARNING.md`).

**Tonight**

| Block | Build | Done when |
|---|---|---|
| 0. Setup | Tools, accounts, repo, empty frontend and backend, CI | Both servers run, CI is green |
| 1. Data | Tables, 40 launch recipes, ingredients with USDA nutrition | Macros for 5 recipes match a hand check |
| 2. Prices | Store interface, Kroger adapter, size parser, estimates | Real prices for a real ZIP, with nothing saved |
| 3. Optimizer | Greedy, CP-SAT, targets, `/plans` | A real plan comes back under budget |

**Tomorrow**

| Block | Build | Done when |
|---|---|---|
| 4. AI | Free-text parsing, gap recipes, tools, evals | Evals run with 0 allergen leaks |
| 5. Planner | Theme, tiles, all steps, plan page | Full flow works on a phone and a laptop |
| 6. Deploy | Docker, Cloud Run, Vercel, limits, alerts | The public link makes a plan |
| 7. Polish | Cover, dark mode, motion, About, Playwright | Accessibility check passes, end-to-end test is green |
| 8. Numbers | 200-scenario benchmark, eval report, README | Results are in the README with how they were measured |
| 9. If time allows | Google sign-in, saved plans, favorites | |

Deploy comes before polish on purpose, so there's a working link even if time runs out. **If you fall behind,** cut block 9 first, then motion, then gap recipes. Keep the benchmark.

## 11. After launch

1. Add Chop to the General resume, with measured numbers only.
2. Add an interview-prep section to the Resume Reviews PDF, built from the block summaries.
3. Add it to the portfolio at ayotaiwo41.github.io.
4. Record a short demo and request the Instacart production key.
5. Kroger cart, then real price sources for the other stores.

## Sources

Kroger limits: [kroger-api on PyPI](https://pypi.org/project/kroger-api/). Instacart review: [pre-launch checklist](https://docs.instacart.com/developer_platform_api/guide/concepts/launch_activities/pre-launch_checklist). Kroger rules: [acceptable use](https://developer.kroger.com/documentation/public/getting-started/acceptable-use) and [terms](https://developer.kroger.com/terms). Calorie floors: [Livestrong, citing Harvard Health Publishing](https://livestrong.com/article/13724462-minimum-calories-weight-loss). Nutrition data: [USDA FoodData Central](https://fdc.nal.usda.gov/api-guide). Gemini models: [Google](https://ai.google.dev/gemini-api/docs/models).
