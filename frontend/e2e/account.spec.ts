import { EVERYTHING, expect, NOTHING, PLAN_ID, signIn, test } from "./fake-backend";

test("signing in goes to Google and comes back to the same plan", async ({ page }) => {
  let asked: URL | undefined;
  await page.route("http://auth.test/**", (route) => {
    asked = new URL(route.request().url());
    return route.fulfill({ contentType: "text/html", body: "Google" });
  });
  await page.goto(`/plans/${PLAN_ID}`);
  await page.getByRole("button", { name: "Sign in to save this plan" }).click();
  await page.waitForURL("http://auth.test/**");
  expect(asked?.pathname).toBe("/auth/v1/authorize");
  expect(asked?.searchParams.get("provider")).toBe("google");
  expect(asked?.searchParams.get("redirect_to")).toMatch(new RegExp(`/plans/${PLAN_ID}$`));
  expect(asked?.searchParams.get("code_challenge")).toBeTruthy();
});

test("saves a plan and a favorite, then lists them", async ({ page, backend }) => {
  backend.replies["/me/saved"] = { body: NOTHING };
  backend.replies[`/me/plans/${PLAN_ID}`] = { status: 204 };
  backend.replies["/me/recipes/jollof-rice-chicken"] = { status: 204 };
  await signIn(page);
  await page.goto(`/plans/${PLAN_ID}`);

  const save = page.getByRole("button", { name: "Save plan" });
  await expect(save).toBeEnabled();
  backend.replies["/me/saved"] = { body: { ...EVERYTHING, favorites: [] } };
  await save.click();
  await expect(page.getByRole("button", { name: "Plan saved" })).toHaveAttribute("aria-pressed", "true");

  backend.replies["/me/saved"] = { body: EVERYTHING };
  const heart = page.getByRole("button", { name: "Favorite Jollof rice with chicken" });
  await heart.click();
  await expect(heart).toHaveAttribute("aria-pressed", "true");

  const changes = backend.sent.filter(({ method, path }) => method === "PUT" && path.startsWith("/me/"));
  expect(changes.map(({ path }) => path)).toEqual([`/me/plans/${PLAN_ID}`, "/me/recipes/jollof-rice-chicken"]);
  expect(changes.every(({ token }) => token === "Bearer fake-token")).toBe(true);

  await page.getByRole("link", { name: "Saved" }).click();
  await expect(page.getByRole("link", { name: "10 meals from Aldi" })).toHaveAttribute("href", `/plans/${PLAN_ID}`);
  await expect(page.getByRole("heading", { name: "Jollof rice with chicken" })).toBeVisible();
});

test("deleting an account asks first, then signs out", async ({ page, backend }) => {
  backend.replies["/me/saved"] = { body: EVERYTHING };
  backend.replies["DELETE /me"] = { status: 204 };
  await page.route("http://auth.test/**", (route) => route.fulfill({ status: 204 }));
  await signIn(page);
  await page.goto("/saved");
  await page.getByRole("button", { name: "Delete account…" }).click();
  expect(backend.sent.some(({ method }) => method === "DELETE")).toBe(false);
  await page.getByRole("button", { name: "Delete my account" }).click();
  await expect(page.getByRole("button", { name: "Continue with Google" })).toBeVisible();
  expect(backend.sent.filter(({ method }) => method === "DELETE").map(({ path }) => path)).toEqual(["/me"]);
  expect(await page.evaluate(() => localStorage.getItem("chop-sign-in"))).toBeNull();
});

test("says what went wrong when saved things can't load", async ({ page, backend }) => {
  backend.replies["/me/saved"] = { status: 503, body: { detail: "Saved things aren't available right now." } };
  await signIn(page);
  await page.goto("/saved");
  await expect(page.getByText("Saved things aren't available right now.")).toBeVisible();
  backend.replies["/me/saved"] = { body: NOTHING };
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("No saved plans yet.")).toBeVisible();
});

test("explains a sign-in that didn't finish", async ({ page }) => {
  await page.goto("/saved?error=access_denied&error_description=denied");
  await expect(page.getByText("Google sign-in didn’t finish. Try again.")).toBeVisible();
});
