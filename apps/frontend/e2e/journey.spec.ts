import { readFile } from "node:fs/promises";

import { expect, test } from "@playwright/test";

import { PASSWORD, signUp, uploadProject, VULNERABLE, watchForErrors, zip } from "./helpers";

test("a customer signs up, scans, fixes, rescans and signs out", async ({ page }) => {
  const problems = watchForErrors(page);
  const email = await signUp(page);
  await expect(page.getByText("Add your first project.")).toBeVisible();

  await uploadProject(page, "Shop API", VULNERABLE);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Shop API");
  await expect(page.locator("body")).not.toContainText("AKIAIOSFODNN7EXAMPLE");

  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Report", exact: true }).click();
  const report = await readFile(await (await download).path(), "utf8");
  expect(report).toContain("Shop API");
  expect(report).not.toContain("AKIAIOSFODNN7EXAMPLE");

  await page.getByRole("button", { name: /shell=True|runner\.py/ }).first().click();
  await page.getByRole("button", { name: "Fix", exact: true }).click();
  await expect(page).toHaveURL(/\/fixes\//);
  await expect(page.getByText("+    return subprocess.run(command, shell=False)")).toBeVisible();

  await page.goto("/");
  await expect(page.getByText("ready for your approval")).toBeVisible();
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page).toHaveURL(/\/fixes\//);
  await expect(page.getByText("Verified", { exact: true })).toBeVisible();
  await expect(page.getByText("this finding is gone")).toBeVisible();
  const patch = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download patch" }).click();
  expect((await patch).suggestedFilename()).toMatch(/\.patch$/);

  await page.goto("/projects");
  await page.getByRole("link", { name: /Shop API/ }).click();
  await page.getByLabel("New version as ZIP").setInputFiles({
    name: "v2.zip",
    mimeType: "application/zip",
    buffer: zip({ "shop/calc.py": "print('safe')\n" }),
  });
  await expect(page).toHaveURL(/\/scans\//);
  await expect(page.getByText("No findings", { exact: true })).toBeVisible();
  await expect(page.getByText(/^Fixed \(\d+\)$/)).toBeVisible();

  await page.goto("/");
  await expect(page.getByText("All clear. No open findings in your projects.")).toBeVisible();

  await page.getByRole("button", { name: "Your account" }).first().click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/projects");
  await expect(page).toHaveURL(/\/login\?next=%2Fprojects/);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/projects$/);
  await expect(page.getByText("Shop API")).toBeVisible();
  expect(problems).toEqual([]);
});

test("a finding without an automatic fix gives steps", async ({ page }) => {
  await signUp(page);
  await uploadProject(page, "Calc", { "calc.py": VULNERABLE["shop/calc.py"] });
  await page.getByRole("button", { name: /calc\.py/ }).first().click();
  await page.getByRole("button", { name: "Fix", exact: true }).click();
  await expect(page.getByText("This one needs a person.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve and check" })).toHaveCount(0);
});

test("accounts cannot open each other's work", async ({ page, browser }) => {
  await signUp(page);
  await uploadProject(page, "Private", VULNERABLE);
  const url = page.url();
  const other = await (await browser.newContext()).newPage();
  await signUp(other, "Someone Else");
  await other.goto(url);
  await expect(other.getByRole("heading", { name: "Private" })).toHaveCount(0);
  await expect(other.getByText("Page not found")).toBeVisible();
});

test("an expired access cookie renews without a password", async ({ page, context }) => {
  await signUp(page);
  await page.waitForTimeout(5_100);
  await context.clearCookies({ name: "sb_access" });
  await page.goto("/settings");
  await expect(page).toHaveURL(/\/settings$/);
  await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();

  await page.waitForTimeout(5_100);
  await context.clearCookies({ name: "sb_access" });
  await page.getByLabel("Name", { exact: true }).fill("New Name");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Saved.")).toBeVisible();
});

test("sign-in explains wrong passwords and slows down guessing", async ({ page }) => {
  const email = await signUp(page);
  await page.context().clearCookies();
  await page.goto("/login?next=//evil.example");
  await page.getByLabel("Email").fill(email);
  for (let attempt = 0; attempt < 3; attempt += 1) {
    await page.getByLabel("Password").fill(`wrong-${attempt}`);
    const answer = page.waitForResponse(/auth\/login/);
    await page.getByRole("button", { name: "Sign in" }).click();
    expect((await answer).status()).toBe(401);
    await expect(page.getByText("The email or password is incorrect.")).toBeVisible();
  }
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Too many failed sign-in attempts")).toBeVisible();
  await expect(page).toHaveURL(/localhost:3000\/login/);
});

test("search, rules, settings and account deletion work", async ({ page }) => {
  const problems = watchForErrors(page);
  await signUp(page);
  await uploadProject(page, "Findable", VULNERABLE);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Good");
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: "Search" }).fill("findable uploaded");
  await expect(page.getByRole("option")).toHaveCount(1);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/projects\/\d+/);

  await page.getByRole("button", { name: "Delete project" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete project" }).click();
  await expect(page.getByText("No projects yet")).toBeVisible();

  await page.goto("/rules?q=SEC-PY-001");
  await expect(page.getByText("SEC-PY-001 ·")).toBeVisible();

  await page.goto("/settings");
  await page.getByLabel("Your password").fill(PASSWORD);
  await page.getByRole("button", { name: "Delete my account" }).click();
  await expect(page).toHaveURL(/\/login/);
  expect(problems).toEqual([]);
});

test("long lists are paged and can be searched", async ({ page }) => {
  const problems = watchForErrors(page);
  await signUp(page);
  const files = Object.fromEntries(
    Array.from({ length: 60 }, (_, index) => [`part_${index}.py`, "result = eval(text)\n"]),
  );
  await uploadProject(page, "Busy shop", files);
  const rows = page.locator("main li button[aria-expanded]");
  await expect(rows).toHaveCount(50);
  await page.getByRole("button", { name: "Show 10 more of 60" }).click();
  await expect(rows).toHaveCount(60);

  await page.getByLabel("Filter findings").fill("part_42");
  await expect(rows).toHaveCount(1);
  await page.getByLabel("Filter findings").fill("nothing like this");
  await expect(page.getByText("No findings match")).toBeVisible();
  await page.getByLabel("Filter findings").fill("");
  await expect(rows).toHaveCount(50);

  // A link to one finding opens it, also when it is further down than the first page.
  const last = await page.evaluate(async () => {
    const scan = window.location.pathname.split("/").pop();
    const answer = await fetch(`/api/securebox/scans/${scan}/findings?limit=1&offset=59`);
    return (await answer.json()).items[0] as { fingerprint: string; path: string };
  });
  await page.goto(`${page.url().split("#")[0]}?from=link#f-${last.fingerprint}`);
  const opened = page.locator('main li button[aria-expanded="true"]');
  await expect(opened).toHaveCount(1);
  await expect(opened).toContainText(last.path);

  await page.goto("/projects?q=busy");
  await expect(page.getByRole("link", { name: /Busy shop/ })).toBeVisible();
  await page.getByLabel("Find a project").fill("zebra");
  await page.getByRole("button", { name: "Find" }).click();
  await expect(page.getByText("No projects match")).toBeVisible();
  await page.getByRole("link", { name: "Clear" }).click();
  await expect(page.getByRole("link", { name: /Busy shop/ })).toBeVisible();
  expect(problems).toEqual([]);
});

test("the wallet shows each project's findings and opens it", async ({ page }) => {
  await signUp(page);
  const wallet = page.getByRole("region", { name: "Projects" });
  await expect(wallet.getByText("Your projects will sit here as cards")).toBeVisible();
  await expect(wallet.getByRole("button")).toHaveCount(0);

  await uploadProject(page, "Runner", { "runner.py": VULNERABLE["shop/runner.py"] });
  await page.goto("/");
  await uploadProject(page, "Clean", { "a.py": "print('safe')\n" });
  await page.goto("/");
  const total = await wallet.locator(".wallet-value").innerText();
  expect(Number(total)).toBeGreaterThan(0);

  // The lower part of a card is behind the next one, so click the visible top.
  const position = { x: 40, y: 15 };
  await wallet.getByRole("button", { name: /^Clean/ }).click({ position });
  await expect(wallet.locator(".wallet-value")).toHaveText("0");
  await expect(wallet.getByText("Open in Clean")).toBeVisible();
  await wallet.getByRole("button", { name: /^Runner/ }).click({ position });
  await expect(wallet.locator(".wallet-value")).toHaveText(total);

  await wallet.getByRole("button", { name: "Pull cards out" }).click();
  await expect(wallet.locator('[data-raised="true"]')).toHaveCount(2);
  await wallet.getByRole("link", { name: "Open project" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Runner");
});
