import { test as base, expect, type Page } from "@playwright/test";

import foods from "./fixtures/foods.json" with { type: "json" };
import plan from "./fixtures/plan.json" with { type: "json" };
import targets from "./fixtures/targets.json" with { type: "json" };

type Reply = { status?: number; body?: unknown };
type Sent = { method: string; path: string; body: unknown; token: string | undefined };
type Backend = { replies: Record<string, Reply>; sent: Sent[] };

export const PLAN_ID = plan.plan.id;

/** Answers every backend request from saved files, and fails the test if the page contacts anything else. */
export const test = base.extend<{ backend: Backend }>({
  backend: [
    async ({ page, baseURL }, run) => {
      const backend: Backend = {
        replies: {
          "/ingredients": { body: foods },
          "/targets": { body: targets },
          "/plans": { body: plan },
          [`/plans/${PLAN_ID}`]: { body: plan },
        },
        sent: [],
      };
      const unexpected: string[] = [];
      await page.route("**/*", async (route) => {
        const request = route.request();
        const url = new URL(request.url());
        if (url.origin === baseURL || !url.protocol.startsWith("http")) return route.continue();
        const reply = url.hostname === "api.test" ? (backend.replies[`${request.method()} ${url.pathname}`] ?? backend.replies[url.pathname]) : undefined;
        if (!reply) {
          unexpected.push(request.url());
          return route.abort();
        }
        backend.sent.push({
          method: request.method(),
          path: url.pathname,
          body: request.postDataJSON(),
          token: request.headers().authorization,
        });
        return route.fulfill({
          status: reply.status ?? 200,
          ...(reply.body === undefined ? {} : { json: reply.body }),
          headers: {
            "access-control-allow-origin": "*",
            "access-control-allow-headers": "*, authorization",
            "access-control-allow-methods": "*",
          },
        });
      });
      await run(backend);
      expect(unexpected).toEqual([]);
    },
    { auto: true },
  ],
});

export const EVERYTHING = {
  plans: [{
    id: PLAN_ID, saved_at: "2027-01-01T18:00:00Z", store: "aldi", budget_cents: 5000, meals: 10,
    recipes: plan.plan.recipes.map(({ recipe }) => recipe.name),
  }],
  favorites: [{ ...plan.plan.recipes[0], meals: 1 }],
};
export const NOTHING = { plans: [], favorites: [] };

/** Puts a made-up, unexpired sign-in where the real one would be. */
export async function signIn(page: Page) {
  const session = {
    access_token: "fake-token", refresh_token: "fake", token_type: "bearer", expires_in: 86_400,
    expires_at: Math.floor(Date.now() / 1000) + 86_400,
    user: { id: "11111111-1111-4111-8111-111111111111", aud: "authenticated", app_metadata: {}, user_metadata: {}, created_at: "2027-01-01T00:00:00Z" },
  };
  await page.goto("/about");
  await page.evaluate((value) => localStorage.setItem("chop-sign-in", value), JSON.stringify(session));
}

export const choose = (page: Page, text: string) => page.locator("label", { hasText: text }).first().click();
export const next = (page: Page) => page.getByRole("button", { name: /^Next/ }).click();

export async function goToBudget(page: Page) {
  await page.goto("/planner");
  await choose(page, "Aldi");
  await next(page);
  await next(page);
  await next(page);
  await choose(page, "Stovetop");
  await next(page);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("What’s the budget?");
}

export { expect };
