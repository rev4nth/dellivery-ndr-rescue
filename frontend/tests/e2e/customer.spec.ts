import type { Page } from "@playwright/test";

import { API, detail, expect, fresh, test, TOKEN, type Row } from "./support";

const say = async (page: Page, text: string) => {
  await page.locator("input[name=message]").fill(text);
  await page.keyboard.press("Enter");
};
const open = (page: Page, row: Row) => page.goto(`/chat/${row.conversation!.id}`);
const written = async (row: Row) =>
  (await detail(row.id)).actions.map((action: { type: string; status: string }) => [
    action.type,
    action.status,
  ]);

test("books a slot only after the customer presses Yes", async ({ page }) => {
  const row = await fresh("CUSTOMER_NOT_REACHABLE");
  await open(page, row);
  await expect(page.getByRole("heading", { name: `Your ${row.brand} delivery` })).toBeVisible();
  await say(page, "monday morning");
  const yes = page.getByRole("button", { name: "Yes", exact: true });
  await expect(yes).toBeVisible();
  expect(await written(row)).toEqual([]);
  await yes.click();
  await expect(page.getByText(/^Coming Mon/)).toBeVisible();
  await expect(yes).toBeHidden();
  expect(await written(row)).toEqual([["reattempt", "succeeded"]]);
});

test("pressing No changes nothing", async ({ page }) => {
  const row = await fresh("CUSTOMER_NOT_REACHABLE");
  await open(page, row);
  await say(page, "monday morning");
  await page.getByRole("button", { name: "No", exact: true }).click();
  await expect(page.getByText("What would you like to change?")).toBeVisible();
  expect(await written(row)).toEqual([]);
});

test("corrects an address given in pieces, after a bad pincode", async ({ page }) => {
  const row = await fresh("ADDRESS_ISSUE");
  await open(page, row);
  await say(page, "flat 12 MG Road, near City Mall, 99999");
  await expect(page.getByRole("log")).toContainText("A pincode has 6 digits");
  await say(page, "411021");
  await page.getByRole("button", { name: "Yes", exact: true }).click();
  await expect(page.getByText("Your address has been updated.")).toBeVisible();
  expect((await detail(row.id)).shipment.address.pincode).toBe("411021");
});

test("shows the real payment link", async ({ page }) => {
  const row = await fresh("COD_NOT_READY");
  await open(page, row);
  await say(page, "can I pay online?");
  await page.getByRole("button", { name: "Yes", exact: true }).click();
  await expect(page.getByRole("link", { name: /pay\.dellivery\.example/ })).toHaveAttribute(
    "href",
    new RegExp(row.awb),
  );
});

test("the page around the chat speaks Tamil and Hindi", async ({ page }) => {
  const tamil = await fresh("CUSTOMER_NOT_REACHABLE", "ta");
  await open(page, tamil);
  await expect(page.locator("main")).toHaveAttribute("lang", "ta");
  await say(page, "திங்கட்கிழமை காலை");
  await page.getByRole("button", { name: "ஆம்", exact: true }).click();
  await expect(page.locator("header")).toContainText("காலை");
  const hindi = await fresh("CUSTOMER_NOT_REACHABLE", "hi");
  await open(page, hindi);
  await say(page, "सोमवार शाम");
  await page.getByRole("button", { name: "हाँ", exact: true }).click();
  await expect(page.locator("header")).toContainText("शाम");
});

test("STOP closes the chat for good", async ({ page, request }) => {
  const row = await fresh("CUSTOMER_REFUSED");
  await open(page, row);
  await say(page, "STOP");
  await expect(page.getByText("You opted out, so this chat is closed.")).toBeVisible();
  await expect(page.locator("input[name=message]")).toHaveCount(0);
  const base = `${API}/api/v1/conversations/${row.conversation!.id}`;
  const headers = { "X-Ops-Token": TOKEN };
  const call = await request.post(`${base}/call`, { headers, data: { actor: "Fatima" } });
  expect(call.status()).toBe(409);
});

test.describe("offline", () => {
  test.use({ expected: /ERR_|Failed to load resource/ });

  test("an unsent message is kept so it can be sent again", async ({ page }) => {
    const row = await fresh("CUSTOMER_NOT_REACHABLE");
    await open(page, row);
    await expect(page.locator("input[name=message]")).toBeVisible();
    await page.route("**/messages", (route) => route.abort());
    await say(page, "monday evening");
    await expect(page.getByText("Your message was not sent")).toBeVisible();
    await expect(page.locator("input[name=message]")).toHaveValue("monday evening");
    await page.unroute("**/messages");
    await page.keyboard.press("Enter");
    await expect(page.getByRole("button", { name: "Yes", exact: true })).toBeVisible();
  });
});

test.describe("wrong link", () => {
  test.use({ expected: /404/ });

  test("is explained", async ({ page }) => {
    await page.goto("/chat/00000000-0000-0000-0000-000000000000");
    await expect(page.getByText("This chat link is not valid")).toBeVisible();
  });
});

/** Replaces the browser's speech features, which need a real microphone and speaker. */
const fakeSpeech = (page: Page, heard: string[] | "blocked") =>
  page.addInitScript((script) => {
    const said: string[] = [];
    Object.assign(window, {
      said,
      SpeechSynthesisUtterance: function (this: { text: string }, text: string) {
        this.text = text;
      },
      SpeechRecognition: undefined,
      webkitSpeechRecognition: function (this: Record<string, (event?: unknown) => void>) {
        this.start = () => {
          const text = script === "blocked" ? "" : script.shift();
          setTimeout(() => {
            if (script === "blocked") this.onerror({ error: "not-allowed" });
            if (text) this.onresult({ results: [[{ transcript: text }]] });
            this.onend();
          }, 50);
        };
        this.abort = () => setTimeout(() => this.onend(), 0);
      },
    });
    Object.defineProperty(window, "speechSynthesis", {
      value: {
        getVoices: () => [],
        cancel: () => undefined,
        speak: (utterance: { text: string; onend: () => void }) => {
          said.push(utterance.text);
          setTimeout(() => utterance.onend(), 20);
        },
      },
    });
  }, heard);

const ring = (row: Row) =>
  fetch(`${API}/api/v1/conversations/${row.conversation!.id}/call`, {
    method: "POST",
    headers: { "X-Ops-Token": TOKEN, "Content-Type": "application/json" },
    body: JSON.stringify({ actor: "Fatima" }),
  });

const spoken = (page: Page) =>
  page.evaluate(() => (window as unknown as { said: string[] }).said.join(" | "));
const panel = (page: Page) => page.getByRole("region", { name: "Simulated voice call" });

test("simulated call: books by voice, asks for more, says goodbye and hangs up", async ({
  page,
}) => {
  const row = await fresh("CUSTOMER_NOT_REACHABLE");
  await fakeSpeech(page, ["monday evening", "yes", "no that's all"]);
  await ring(row);
  await open(page, row);
  await expect(page.getByText("This is not a phone call.")).toBeVisible();
  await page.getByRole("button", { name: "Answer" }).click();
  await expect(page.getByText(/^Coming Mon/)).toBeVisible();
  await expect(panel(page)).toContainText("Call ended");
  await expect(panel(page)).toBeHidden();
  expect(await spoken(page)).toMatch(/anything else.*Goodbye/);
  expect(await written(row)).toEqual([["reattempt", "succeeded"]]);
  const types = (await detail(row.id)).timeline.map((event: { type: string }) => event.type);
  expect(types.at(-1)).toBe("call_completed");
});

test("simulated call: hangs up when nobody speaks", async ({ page }) => {
  const row = await fresh("CUSTOMER_NOT_REACHABLE");
  await fakeSpeech(page, []);
  await ring(row);
  await open(page, row);
  await page.getByRole("button", { name: "Answer" }).click();
  await expect(panel(page)).toContainText("Call ended");
  expect(await spoken(page)).toMatch(/still there.*can't hear you.*Goodbye/);
  expect(await written(row)).toEqual([]);
  // The chat goes on after the call.
  await say(page, "monday evening");
  await expect(page.getByRole("button", { name: "Yes", exact: true })).toBeVisible();
});

test("simulated call: the customer can hang up at any time", async ({ page }) => {
  const row = await fresh("CUSTOMER_NOT_REACHABLE");
  await fakeSpeech(page, ["monday evening", "bye"]);
  await ring(row);
  await open(page, row);
  await page.getByRole("button", { name: "Answer" }).click();
  await expect(panel(page)).toContainText("Call ended");
  expect(await spoken(page)).toContain("Nothing has been changed");
  expect(await written(row)).toEqual([]);
});

test("a blocked microphone is explained and typing still works", async ({ page }) => {
  const row = await fresh("CUSTOMER_NOT_REACHABLE");
  await fakeSpeech(page, "blocked");
  await ring(row);
  await open(page, row);
  await page.getByRole("button", { name: "Answer" }).click();
  await expect(page.getByText("The microphone is blocked.")).toBeVisible();
  await say(page, "monday evening");
  await expect(page.getByRole("button", { name: "Yes", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "End call" }).click();
});

test("an address is never asked for or read out by voice", async ({ page }) => {
  const row = await fresh("ADDRESS_ISSUE");
  await fakeSpeech(page, []);
  await ring(row);
  await open(page, row);
  await page.getByRole("button", { name: "Answer" }).click();
  await expect(page.getByText("Type the address below.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Tap to speak" })).toHaveCount(0);
  await say(page, "flat 9 Rose Villa, near Lake Gate, 411021");
  await expect(page.getByRole("button", { name: "Yes", exact: true })).toBeVisible();
  const said = await page.evaluate(() => (window as unknown as { said: string[] }).said.join(" "));
  expect(said).not.toContain("Rose Villa");
  expect(said).not.toContain("411021");
});
