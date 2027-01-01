import { test as base, expect, type Page } from "@playwright/test";

import foods from "./fixtures/foods.json" with { type: "json" };
import plan from "./fixtures/plan.json" with { type: "json" };
import targets from "./fixtures/targets.json" with { type: "json" };

type Reply = { status?: number; body: unknown };
type Backend = { replies: Record<string, Reply>; sent: { path: string; body: unknown }[] };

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
        const reply = url.hostname === "api.test" ? backend.replies[url.pathname] : undefined;
        if (!reply) {
          unexpected.push(request.url());
          return route.abort();
        }
        backend.sent.push({ path: url.pathname, body: request.postDataJSON() });
        return route.fulfill({
          status: reply.status ?? 200,
          json: reply.body,
          headers: { "access-control-allow-origin": "*" },
        });
      });
      await run(backend);
      expect(unexpected).toEqual([]);
    },
    { auto: true },
  ],
});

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
