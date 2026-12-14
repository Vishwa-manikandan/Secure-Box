import { expect, test } from "@playwright/test";

test("landing page explains the product", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Not the secrets");
  await expect(page.getByRole("form", { name: "Start a scan" })).toBeVisible();
});

test("rule catalog is served from the API", async ({ page }) => {
  await page.goto("/rules");
  await expect(page.getByRole("heading", { name: "Rule catalog" })).toBeVisible();
  await expect(page.getByText("SECRET-AWS-ACCESS-KEY")).toBeVisible();
  await expect(page.getByText("SEC-PY-001")).toBeVisible();
});

test("scan history is reachable", async ({ page }) => {
  await page.goto("/scans");
  await expect(page.getByRole("heading", { name: "Scans" })).toBeVisible();
});

test("a scan can be started and inspected", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Repository path").fill("app");
  await page.getByLabel("Label").fill("E2E smoke");
  await page.getByRole("button", { name: "Scan repository" }).click();

  await expect(page).toHaveURL(/\/scans\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("heading", { name: "E2E smoke" })).toBeVisible();
  await expect(page.getByText("Completed")).toBeVisible();
  await expect(page.getByText("Coverage")).toBeVisible();
});

test("unknown scans render the not-found page", async ({ page }) => {
  await page.goto("/scans/00000000-0000-0000-0000-000000000000");
  await expect(page.getByRole("heading", { name: "That scan does not exist" })).toBeVisible();
});
