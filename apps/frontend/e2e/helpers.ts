import { randomUUID } from "node:crypto";

import { expect, type Page } from "@playwright/test";

/** Where e2e/mail-server.mjs shows the emails it received. */
export const MAIL_URL = "http://127.0.0.1:8026";
export const PASSWORD = "correct horse battery";

export async function signUp(page: Page, name = "Mona Lisa"): Promise<string> {
  const email = `${randomUUID()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Name").fill(name);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText(name.split(" ")[0]!);
  return email;
}

function crc32(data: Buffer): number {
  let crc = ~0;
  for (const byte of data) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return ~crc >>> 0;
}

/** Build a small uncompressed ZIP without adding a dependency. */
export function zip(files: Record<string, string>): Buffer {
  const parts: Buffer[] = [];
  const directory: Buffer[] = [];
  let offset = 0;
  for (const [name, content] of Object.entries(files)) {
    const path = Buffer.from(name);
    const data = Buffer.from(content);
    const fields = Buffer.alloc(26);
    fields.writeUInt16LE(20, 0);
    fields.writeUInt32LE(crc32(data), 10);
    fields.writeUInt32LE(data.length, 14);
    fields.writeUInt32LE(data.length, 18);
    fields.writeUInt16LE(path.length, 22);
    parts.push(Buffer.from("PK\x03\x04", "latin1"), fields, path, data);
    const tail = Buffer.alloc(14);
    tail.writeUInt32LE(offset, 10);
    directory.push(Buffer.from("PK\x01\x02\x14\x00", "latin1"), fields, tail, path);
    offset += 30 + path.length + data.length;
  }
  const central = Buffer.concat(directory);
  const count = Object.keys(files).length;
  const end = Buffer.alloc(18);
  end.writeUInt16LE(count, 4);
  end.writeUInt16LE(count, 6);
  end.writeUInt32LE(central.length, 8);
  end.writeUInt32LE(offset, 12);
  return Buffer.concat([...parts, central, Buffer.from("PK\x05\x06", "latin1"), end]);
}

export const VULNERABLE = {
  "shop/runner.py":
    "import subprocess\n\n\ndef run(command):\n    return subprocess.run(command, shell=True)\n",
  "shop/config.py": 'AWS_ACCESS_KEY_ID = "AKIAIOSFODNN7EXAMPLE"\n',
  "shop/client.py": "import requests\n\nrequests.get(url, verify=False)\n",
  "shop/calc.py": "def compute(text):\n    return eval(text)\n",
  "README.md": "# Shop\n",
};

export async function uploadProject(page: Page, name: string, files: Record<string, string>) {
  await page.getByRole("button", { name: "Add project" }).first().click();
  await page.getByText("ZIP file", { exact: true }).click();
  await page.getByLabel("Project name").fill(name);
  await page
    .getByLabel("ZIP file")
    .last()
    .setInputFiles({ name: "code.zip", mimeType: "application/zip", buffer: zip(files) });
  await page.getByRole("button", { name: "Add and scan" }).click();
  await expect(page).toHaveURL(/\/scans\/[0-9a-f-]{36}/);
  await expect(page.getByRole("heading", { name: "Findings" })).toBeVisible();
}

/** Fail the test on any script error, console error or 5xx answer. */
export function watchForErrors(page: Page): string[] {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(`script on ${page.url()}: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console: ${message.text()}`);
  });
  page.on("response", (response) => {
    if (response.status() >= 500) problems.push(`${response.status()}: ${response.url()}`);
  });
  return problems;
}
