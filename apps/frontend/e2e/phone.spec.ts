import { expect, test } from "@playwright/test";

import { signUp, uploadProject, VULNERABLE, watchForErrors } from "./helpers";

test("every screen fits a phone and the bottom bar works", async ({ page }) => {
  const problems = watchForErrors(page);
  await signUp(page);
  await uploadProject(page, "Phone project with quite a long name for a small screen", VULNERABLE);
  const scan = new URL(page.url()).pathname;
  await page.getByRole("button", { name: /runner\.py/ }).first().click();
  await page.getByRole("button", { name: "Fix", exact: true }).click();
  await expect(page).toHaveURL(/\/fixes\/./);
  const fix = new URL(page.url()).pathname;
  for (const path of ["/", "/projects", "/projects/1", "/scans", scan, "/fixes", fix, "/rules", "/settings"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 }).or(page.getByText("Page not found")).first()).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, path).toBe(0);
  }
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Scans" }).click();
  await expect(page).toHaveURL(/\/scans$/);
  expect(problems.filter((problem) => !problem.includes("404"))).toEqual([]);
});
