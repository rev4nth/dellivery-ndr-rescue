import AxeBuilder from "@axe-core/playwright";

import { cases, expect, noSidewaysScroll, signedIn, test } from "./support";

const WIDTHS = [360, 390, 430, 768, 1024, 1440, 1920];

const pages = async () => {
  const [row] = await cases("replied=true");
  return {
    overview: "/",
    cases: "/cases",
    conversation: `/conversations?case=${row.id}`,
    analytics: "/analytics",
    brands: "/brands",
    chat: `/chat/${row.conversation!.id}`,
  };
};
const settled = '[data-slot="skeleton"]';

for (const width of WIDTHS)
  test(`fits a ${width}px screen`, async ({ page }) => {
    await page.setViewportSize({ width, height: width < 700 ? 800 : 900 });
    await page.goto("/");
    await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
    await noSidewaysScroll(page);
    await signedIn(page);
    for (const path of Object.values(await pages())) {
      await page.goto(path);
      await expect(page.locator(settled)).toHaveCount(0);
      await noSidewaysScroll(page);
    }
  });

test("no accessibility violations on any page", async ({ page }) => {
  const found: string[] = [];
  const check = async (name: string) => {
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    found.push(
      ...violations.map((v) => `${name}: ${v.id} at ${v.nodes.map((n) => n.target).join(" | ")}`),
    );
  };
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  await check("sign-in");
  await signedIn(page);
  for (const [name, path] of Object.entries(await pages())) {
    await page.goto(path);
    await expect(page.locator(settled)).toHaveCount(0);
    await check(name);
  }
  await page.goto("/cases");
  await page.locator("tbody tr").first().click();
  await expect(page.getByRole("dialog").getByText("Shipment")).toBeVisible();
  await page.waitForTimeout(400);
  await check("case sheet");
  expect(found).toEqual([]);
});

test("phone: menu drawer, case cards, and list before chat", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signedIn(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Open the menu" }).click();
  await page.getByRole("dialog").getByRole("link", { name: "NDR cases" }).click();
  await expect(page).toHaveURL(/\/cases$/);
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(page.getByRole("table")).toHaveCount(0);
  await page.locator("main ul button").first().click();
  await expect(page.getByRole("dialog").getByText("Failed delivery")).toBeVisible();
  await page.keyboard.press("Escape");

  await page.goto("/conversations");
  await expect(page.getByRole("log")).toHaveCount(0);
  await page.getByRole("region", { name: "Conversation list" }).getByRole("link").first().click();
  await expect(page.getByRole("log")).toBeVisible();
  await page.getByRole("button", { name: "Case details" }).click();
  await expect(page.getByRole("dialog").getByText("Shipment")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("link", { name: "Back to the list" }).click();
  await expect(page.getByRole("log")).toHaveCount(0);
});

test("phone: everything you tap is at least 32px high", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signedIn(page);
  for (const path of Object.values(await pages())) {
    await page.goto(path);
    await expect(page.locator(settled)).toHaveCount(0);
    const small = await page.evaluate(() =>
      [...document.querySelectorAll("button, select, input:not([type=radio],[type=checkbox])")]
        .filter((el) => (el as HTMLElement).offsetParent)
        .map((el) => ({ box: el.getBoundingClientRect(), text: el.textContent || el.ariaLabel }))
        .filter(({ box }) => box.height < 31.5)
        .map(({ text, box }) => `${text} ${box.height}px`),
    );
    expect(small, path).toEqual([]);
  }
});

test("the menu collapses and stays collapsed", async ({ page }) => {
  await signedIn(page);
  await page.goto("/");
  await page.getByRole("button", { name: "Collapse the menu" }).click();
  await page.reload();
  await expect(page.getByRole("button", { name: "Expand the menu" })).toBeVisible();
  await expect(page.getByRole("link", { name: "NDR cases" })).toBeVisible();
});

test("keyboard: skip link, visible focus and focus kept in dialogs", async ({ page }) => {
  await signedIn(page);
  await page.goto("/cases");
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  const opener = page.locator("tbody button").first();
  await opener.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  for (let step = 0; step < 12; step += 1) await page.keyboard.press("Tab");
  expect(await dialog.evaluate((el) => el.contains(document.activeElement))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(opener).toBeFocused();
});
