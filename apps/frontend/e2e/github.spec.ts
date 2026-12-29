import { expect, test } from "@playwright/test";

import { signUp } from "./helpers";

// Needs the internet, so it runs only with SECUREBOX_E2E_GITHUB=1.
test("a public GitHub repository is imported, scanned and updated", async ({ page }) => {
  await signUp(page);
  await page.getByRole("button", { name: "Add project" }).first().click();
  await page.getByLabel("Repository").fill("https://github.com/Vishwa-manikandan/Secure-Box");
  await page.getByRole("button", { name: "Add and scan" }).click();
  await expect(page).toHaveURL(/\/scans\/[0-9a-f-]{36}/, { timeout: 45_000 });
  await expect(page.getByRole("heading", { name: "Findings" })).toBeVisible({ timeout: 45_000 });
  await page.goto("/projects");
  await page.getByRole("link", { name: /Secure-Box/ }).click();
  await page.getByRole("button", { name: "Get latest and scan" }).click();
  await expect(page).toHaveURL(/\/scans\//, { timeout: 45_000 });
  await expect(page.getByText("Since the last scan")).toBeVisible({ timeout: 45_000 });
});
