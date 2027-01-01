import { choose, expect, goToBudget, next, PLAN_ID, test } from "./fake-backend";

test("goes from the cover to a finished plan", async ({ page, backend }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Start a plan" }).click();
  await choose(page, "Aldi");
  await next(page);

  await page.getByText("Fit it to your body (optional)").click();
  await page.getByRole("textbox", { name: "Weight" }).fill("187");
  await next(page);

  await choose(page, "Peanuts");
  const rice = page.getByRole("button", { name: /^White rice/ });
  await rice.click();
  await expect(rice).toHaveAttribute("aria-pressed", "true");
  await next(page);

  await choose(page, "Stovetop");
  await next(page);
  await page.getByLabel("Budget").fill("50");
  await page.getByLabel("Meals", { exact: true }).fill("10");
  await page.getByRole("button", { name: "Make my plan" }).click();

  await expect(page).toHaveURL(`/plans/${PLAN_ID}`);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("10 meals for $37.59");
  await expect(page.getByText("estimated, before tax").first()).toBeVisible();

  const request = backend.sent.find(({ path }) => path === "/plans")?.body;
  expect(request).toMatchObject({ store: "aldi", budget_cents: 5000, meals: 10, allergies: ["peanuts"], liked: ["white-rice"] });
  expect(JSON.stringify(request)).not.toContain("187");
  expect(await page.evaluate(() => JSON.stringify({ ...sessionStorage, ...localStorage }))).not.toContain("187");
});

test("a refresh keeps the form but forgets body details", async ({ page }) => {
  await page.goto("/planner");
  await choose(page, "Aldi");
  await next(page);
  await page.getByText("Fit it to your body (optional)").click();
  await page.getByRole("textbox", { name: "Weight" }).fill("187");
  await page.reload();
  await page.getByText("Fit it to your body (optional)").click();
  await expect(page.getByRole("textbox", { name: "Weight" })).toHaveValue("");
  await page.goto("/planner?step=store");
  await expect(page.getByRole("radio", { name: /Aldi/ })).toBeChecked();
});

test("a budget that's too small offers the smallest one that works", async ({ page, backend }) => {
  const planned = backend.replies["/plans"];
  backend.replies["/plans"] = {
    body: { plan: null, smallest_budget_cents: 1683, message: "The smallest budget that works is $16.83." },
  };
  await goToBudget(page);
  await page.getByLabel("Budget").fill("5");
  await page.getByRole("button", { name: "Make my plan" }).click();
  await expect(page.getByText("The smallest budget that works is $16.83.")).toBeVisible();

  backend.replies["/plans"] = planned;
  await page.getByRole("button", { name: "Plan with $16.83" }).click();
  await expect(page).toHaveURL(`/plans/${PLAN_ID}`);
  expect(backend.sent.filter(({ path }) => path === "/plans").at(-1)?.body).toMatchObject({ budget_cents: 1683 });
});

test("says what to do when Kroger refuses", async ({ page, backend }) => {
  const detail = "Kroger isn't letting Chop look up prices here yet. Pick Aldi, Lidl or Publix for estimated prices.";
  backend.replies["/stores"] = { status: 502, body: { detail } };
  await page.goto("/planner");
  await choose(page, "Kroger");
  await page.getByLabel("ZIP code").fill("45202");
  await page.getByRole("button", { name: "Find stores" }).click();
  await expect(page.getByText(detail)).toBeVisible();
});

test("a shared link opens, and a missing one explains itself", async ({ page, backend }) => {
  await page.goto(`/plans/${PLAN_ID}`);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("10 meals");
  backend.replies["/plans/missing"] = { status: 404, body: { detail: "That plan doesn't exist." } };
  await page.goto("/plans/missing");
  await expect(page.getByText("That plan doesn't exist.")).toBeVisible();
});

test("copies the shopping list", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto(`/plans/${PLAN_ID}`);
  await page.getByRole("button", { name: "Copy list" }).click();
  await expect(page.getByText("List copied.")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("Total: $37.59 (estimated, before tax)");
});
