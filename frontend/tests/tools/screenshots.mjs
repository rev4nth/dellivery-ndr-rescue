/**
 * Screenshots of every screen, at phone and desktop size, from the isolated test stack.
 *   node tests/tools/screenshots.mjs <output folder>
 */
import { mkdirSync } from "node:fs";

import { chromium } from "@playwright/test";

const out = process.argv[2];
const web = process.env.WEB_URL ?? "http://127.0.0.1:3020";
const api = process.env.API_URL ?? "http://127.0.0.1:8020";
const token = "e2e-operator-token";
mkdirSync(out, { recursive: true });

const cases = async (query) => {
  const response = await fetch(`${api}/api/v1/cases?${query}`, {
    headers: { "X-Ops-Token": token },
  });
  return (await response.json()).data;
};
const replied = await cases("replied=true");
const rescued = replied.find((r) => r.reason === "ADDRESS_ISSUE" && r.status === "resolved");
const tamil = replied.find((r) => r.conversation.language === "ta");

const browser = await chromium.launch({ channel: "chrome" });
const problems = [];
for (const [size, width, height] of [
  ["desktop", 1440, 900],
  ["mobile", 390, 844],
]) {
  const page = await browser.newPage({ viewport: { width, height } });
  page.on("pageerror", (error) => problems.push(`${size}: ${error.message}`));
  await page.goto(`${web}/`);
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${out}/${size}-1-sign-in.png` });
  await page.evaluate((value) => {
    sessionStorage.setItem("ndr-ops-token", value);
    sessionStorage.setItem("ndr-ops-name", "Fatima");
  }, token);
  for (const [name, path] of [
    ["2-overview", "/"],
    ["3-cases", "/cases"],
    ["4-conversation", `/conversations?case=${rescued.id}`],
    ["5-analytics", "/analytics"],
    ["6-brands", "/brands"],
    ["7-customer-chat", `/chat/${tamil.conversation.id}`],
  ]) {
    await page.goto(web + path);
    await page.waitForFunction(() => !document.querySelector("[data-slot=skeleton]"));
    await page.waitForTimeout(900);
    const over = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    if (over > 0) problems.push(`${size} ${name}: page is ${over}px too wide`);
    await page.screenshot({ path: `${out}/${size}-${name}.png` });
  }
  await page.close();
}
await browser.close();
console.log(problems.length ? problems.join("\n") : "no page errors, no sideways scrolling");
