import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

import { defineConfig, devices } from "@playwright/test";

const backendDirectory = path.resolve(process.cwd(), "../backend");
// A fresh folder per run: tests create their own accounts and projects.
const state = mkdtempSync(path.join(tmpdir(), "securebox-e2e-"));
const python = process.env.SECUREBOX_E2E_PYTHON ?? "python";

export default defineConfig({
  testDir: "./e2e",
  grepInvert: process.env.SECUREBOX_E2E_GITHUB ? undefined : /GitHub/,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: true,
  workers: 3,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : [["list"]],
  use: {
    baseURL: "http://localhost:3000",
    trace: "on-first-retry",
    launchOptions: { executablePath: process.env.SECUREBOX_E2E_CHROMIUM },
  },
  projects: [
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 1000 } },
      testIgnore: /phone\.spec\.ts/,
    },
    { name: "phone", use: { ...devices["Pixel 7"] }, testMatch: /phone\.spec\.ts/ },
  ],
  webServer: [
    {
      command: "node e2e/mail-server.mjs",
      url: "http://127.0.0.1:8026",
      reuseExistingServer: !process.env.CI,
      env: { SMTP_PORT: "8025", HTTP_PORT: "8026" },
    },
    {
      command: `${python} -m uvicorn app.main:app --host 127.0.0.1 --port 8000`,
      cwd: backendDirectory,
      url: "http://127.0.0.1:8000/api/v1/health",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: {
        SECUREBOX_ENVIRONMENT: "test",
        SECUREBOX_DATABASE_URL: `sqlite+pysqlite:///${path.join(state, "e2e.db")}`,
        SECUREBOX_PROJECTS_ROOT: path.join(state, "projects"),
        SECUREBOX_WORKSPACE_ROOT: path.join(state, "workspaces"),
        SECUREBOX_LOGIN_MAX_FAILURES: "3",
        // Tests must not depend on osv.dev.
        SECUREBOX_PACKAGE_CHECK_ENABLED: "false",
        SECUREBOX_SMTP_HOST: "127.0.0.1",
        SECUREBOX_SMTP_PORT: "8025",
        SECUREBOX_SMTP_SECURITY: "none",
        SECUREBOX_MAIL_FROM: "Securebox <no-reply@example.com>",
      },
    },
    {
      command: "bun run build && bun run start",
      url: "http://localhost:3000",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
});
