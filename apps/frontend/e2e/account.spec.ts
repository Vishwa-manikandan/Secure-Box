import { expect, test, type Page } from "@playwright/test";

import { MAIL_URL, PASSWORD, signUp, uploadProject, VULNERABLE, watchForErrors } from "./helpers";

/** The path of the newest link of this kind that was emailed to the address. */
async function emailedLink(page: Page, email: string, kind: "verify" | "reset"): Promise<string> {
  let link = "";
  await expect(async () => {
    const answer = await page.request.get(`${MAIL_URL}/?to=${encodeURIComponent(email)}`);
    // Undo the line breaks and "=" signs of quoted-printable text.
    const text = (await answer.text()).replace(/=\r?\n/g, "").replace(/=3D/g, "=");
    link = new RegExp(`/${kind}#[\\w-]{20,}`).exec(text)?.[0] ?? "";
    expect(link).not.toBe("");
  }).toPass({ timeout: 15_000 });
  return link;
}

test("a customer confirms the email and gets back in after losing the password", async ({ page }) => {
  const problems = watchForErrors(page);
  const email = await signUp(page);
  const banner = page.getByRole("region", { name: "Confirm your email" });
  await expect(banner).toContainText(email);

  await page.goto(await emailedLink(page, email, "verify"));
  await page.getByRole("button", { name: "Confirm my email" }).click();
  await expect(page.getByRole("heading", { name: "Email confirmed" })).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Good");
  await expect(banner).toHaveCount(0);

  await page.context().clearCookies();
  await page.goto("/login");
  await page.getByRole("link", { name: "Forgot password?" }).click();
  await expect(page.getByRole("heading", { name: "Forgot your password?" })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Send the link" }).click();
  await expect(page.getByRole("heading", { name: "Look in your email" })).toBeVisible();

  const link = await emailedLink(page, email, "reset");
  await page.goto(link);
  await page.getByLabel("New password").fill("a brand new password");
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(page.getByRole("heading", { name: "Password changed" })).toBeVisible();
  await page.getByRole("link", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("a brand new password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Good");
  expect(problems).toEqual([]);

  // The link works once, and an unknown address gets the same answer.
  await page.goto("about:blank");
  await page.goto(link);
  await page.getByLabel("New password").fill(PASSWORD);
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(page.getByText("This link is no longer valid.")).toBeVisible();
  await page.getByRole("link", { name: "Send me a new link" }).click();
  await expect(page.getByRole("heading", { name: "Forgot your password?" })).toBeVisible();
  await page.getByLabel("Email").fill("nobody@example.com");
  await page.getByRole("button", { name: "Send the link" }).click();
  await expect(page.getByRole("heading", { name: "Look in your email" })).toBeVisible();
});

test("an ignored finding stops counting and can come back", async ({ page }) => {
  const problems = watchForErrors(page);
  await signUp(page);
  await uploadProject(page, "Noisy", {
    "calc.py": VULNERABLE["shop/calc.py"],
    "runner.py": VULNERABLE["shop/runner.py"],
  });
  await page.getByRole("button", { name: /calc\.py/ }).click();
  await page.getByRole("button", { name: "Ignore", exact: true }).click();
  await page.getByRole("menuitem", { name: "It is a false alarm" }).click();
  await expect(page.getByText("It no longer counts")).toBeVisible();
  await expect(page.getByRole("button", { name: "All 1" })).toBeVisible();
  await expect(page.getByRole("button", { name: /calc\.py/ })).toHaveCount(0);

  await page.getByRole("link", { name: "Open project" }).click();
  await expect(page.getByRole("region", { name: "Newest result" })).toContainText("1Open finding");
  await page.getByRole("link", { name: "Open report" }).click();

  await page.getByRole("button", { name: "Ignored 1" }).click();
  await page.getByRole("button", { name: /calc\.py/ }).click();
  await page.getByRole("button", { name: "Stop ignoring" }).click();
  await expect(page.getByRole("button", { name: "All 2" })).toBeVisible();
  expect(problems).toEqual([]);
});
