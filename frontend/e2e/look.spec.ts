import { AxeBuilder } from "@axe-core/playwright";
import type { Page } from "@playwright/test";

import { choose, EVERYTHING, expect, PLAN_ID, signIn, test } from "./fake-backend";

const PAGES = {
  cover: "/",
  about: "/about",
  store: "/planner?step=store",
  goal: "/planner?step=goal",
  foods: "/planner?step=foods",
  kitchen: "/planner?step=kitchen",
  budget: "/planner?step=budget",
  plan: `/plans/${PLAN_ID}`,
  "signed-out saved page": "/saved",
  "saved page": "/saved",
  "signed-in plan": `/plans/${PLAN_ID}`,
};

const isDark = (page: Page) => page.evaluate(() => document.documentElement.classList.contains("dark"));

const PLAIN_LAYOUT = `
  .bound-page::before, .cover-row { display: none !important }
  .sticky { position: static !important }
  .overflow-x-auto { flex-wrap: wrap !important }
`;

/** Axe can't judge contrast where decoration or the sticky bar overlaps text, so those are moved and "can't tell" fails. */
async function accessibilityProblems(page: Page): Promise<string[]> {
  await page.addStyleTag({ content: PLAIN_LAYOUT });
  const { violations, incomplete } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"])
    .analyze();
  const unsure = incomplete
    .filter(({ id }) => id === "color-contrast")
    .map((check) => ({ ...check, nodes: check.nodes.filter(({ any }) => !any[0]?.message.includes("has no value")) }));
  return [...violations, ...unsure].flatMap(({ id, nodes }) =>
    nodes.map(({ target, any }) => `${id}: ${target} ${any.map(({ message }) => message).join(" ")}`),
  );
}

for (const colorScheme of ["light", "dark"] as const) {
  for (const [name, path] of Object.entries(PAGES)) {
    test(`${name} is accessible and fits in ${colorScheme} mode`, async ({ page, backend }) => {
      await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
      if (name === "saved page" || name === "signed-in plan") {
        backend.replies["/me/saved"] = { body: EVERYTHING };
        await signIn(page);
      }
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      if (name === "signed-out saved page") await expect(page.getByText("Continue with Google")).toBeVisible();
      if (name === "signed-in plan") await expect(page.getByText("Plan saved")).toBeVisible();
      if (name === "saved page") await page.getByText("Delete account…").click();
      if (name === "foods") {
        await choose(page, "Peanuts");
        await page.getByRole("button", { name: /^White rice/ }).click();
      }
      if (name === "goal" || name === "plan") {
        await page.locator("summary").evaluateAll((all) => all.forEach((summary) => (summary as HTMLElement).click()));
      }
      expect(await isDark(page)).toBe(colorScheme === "dark");
      expect(await accessibilityProblems(page)).toEqual([]);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
    });
  }
}

test("the accessibility check catches pale text", async ({ page }) => {
  await page.goto("/about");
  await page.addStyleTag({ content: "main section p { color: #d8cbb0 !important }" });
  expect((await accessibilityProblems(page)).length).toBeGreaterThan(5);
});

test("remembers the theme you pick", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await page.goto("/about");
  expect(await isDark(page)).toBe(true);
  await expect(page.getByRole("button", { name: "Switch to light mode" })).toBeVisible();
});

for (const reducedMotion of ["reduce", "no-preference"] as const) {
  test(`motion with ${reducedMotion}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion });
    await page.addInitScript(() => {
      const moved: string[] = [];
      Object.assign(window, { moved });
      document.addEventListener("animationstart", (event) => {
        if (parseFloat(getComputedStyle(event.target as Element).animationDuration) > 0.001) moved.push(event.animationName);
      });
    });
    await page.goto("/planner?step=foods");
    await page.getByRole("button", { name: /^White rice/ }).click();
    await page.getByRole("button", { name: "Back" }).click();
    await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
    await page.waitForTimeout(100);
    const moved = await page.evaluate(() => (window as unknown as { moved: string[] }).moved);
    expect(moved).toEqual(reducedMotion === "reduce" ? [] : ["stamp", "page-turn"]);
  });
}
