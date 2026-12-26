import { API, cases, detail, expect, fresh, signedIn, test, TOKEN } from "./support";

test.describe("sign-in", () => {
  test.use({ expected: /401/ });

  test("a wrong token is explained, the right one opens the console, signing out closes it", async ({
    page,
  }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("alert").first()).toHaveText("Enter your name.");
    await page.getByLabel("Your name").fill("Fatima");
    const token = page.getByLabel("Operator token");
    await token.fill("wrong");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByText("This token is not correct")).toBeVisible();

    await expect(token).toHaveAttribute("type", "password");
    await page.getByRole("button", { name: "Show token" }).click();
    await expect(token).toHaveAttribute("type", "text");
    await token.fill(` ${TOKEN} `);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();

    await page.reload();
    await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByRole("heading", { name: "Sign in to the console" })).toBeVisible();
  });

  test("a token that stops working returns to sign-in with a reason", async ({ page }) => {
    await page.addInitScript(() => {
      if (sessionStorage.getItem("done")) return;
      sessionStorage.setItem("done", "1");
      sessionStorage.setItem("ndr-ops-token", "expired");
      sessionStorage.setItem("ndr-ops-name", "Fatima");
    });
    await page.goto("/cases");
    await expect(page.getByText("Your session ended")).toBeVisible();
  });
});

test("overview shows the same figures as the API and links to the queue", async ({ page }) => {
  await signedIn(page);
  await page.goto("/");
  const figures = page.getByRole("region", { name: "Key figures" });
  await expect(figures.getByRole("listitem").filter({ hasText: "Received" })).toContainText("120");
  const waiting = (await cases("escalated=true")).length;
  await expect(page.getByText(`${waiting} waiting for a person`)).toBeVisible();
  await expect(page.getByText("Sandbox data")).toBeVisible();
  await expect(page.getByText("Running", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Open queue" }).click();
  await expect(page).toHaveURL(/view=desk/);
  await expect(page.getByLabel("Show")).toHaveValue("desk");
});

test("system panel: who reads messages, and what happens when Redis or Gemini is down", async ({
  page,
}) => {
  const model = (name: string, state: string, wait: number | null, reason: string | null) => ({
    model: name,
    state,
    retry_in_seconds: wait,
    reason,
  });
  let redis = { configured: true, connected: true, latency_ms: 0.8 as number | null };
  let gemini = model("g", "ready", null, null);
  await page.route("**/api/v1/worker", async (route) => {
    const data = await (await route.fetch()).json();
    data.model.configured = true;
    data.redis = redis;
    data.providers = [
      { name: "gemini", recent_calls: 20, recent_ok: 19, median_ms: 1240, models: [gemini] },
      {
        name: "groq",
        recent_calls: 0,
        recent_ok: 0,
        median_ms: null,
        models: [model("q", "ready", null, null)],
      },
    ];
    await route.fulfill({ json: data });
  });
  await signedIn(page);
  await page.goto("/");
  await expect(page.getByText("Connected, 0.8 ms")).toBeVisible();
  await expect(page.getByText("19 of the last 20 calls answered, 1.2 s")).toBeVisible();
  await expect(page.getByText("Standing by")).toBeVisible();

  redis = { configured: true, connected: false, latency_ms: null };
  gemini = model("g", "paused", 45, "HTTP_429");
  await page.reload();
  await expect(page.getByText("Limit reached, next try in 45 s")).toBeVisible();
  await expect(page.getByText("Groq steps in")).toBeVisible();
  await expect(page.getByText("Not reachable", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Everything still works")).toBeVisible();
  if (process.env.SHOT) await page.screenshot({ path: process.env.SHOT });
});

test("cases: search, filter, reload, open and page through", async ({ page }) => {
  await signedIn(page);
  await page.goto("/cases");
  const rows = page.locator("tbody tr");
  await expect(rows).toHaveCount(50);
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("Page 2 of 3")).toBeVisible();

  await page.getByLabel("All reasons").selectOption("ADDRESS_ISSUE");
  await expect(page).toHaveURL(/reason=ADDRESS_ISSUE/);
  await expect(rows.first()).toContainText("Address issue");
  await page.reload();
  await expect(page.getByLabel("All reasons")).toHaveValue("ADDRESS_ISSUE");
  const expected = (await cases("reason=ADDRESS_ISSUE")).length;
  await expect(page.getByText(`${expected} match`)).toBeVisible();

  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByText("120 in total")).toBeVisible();
  const [target] = await cases("reason=COD_NOT_READY");
  await page.getByLabel("Search by AWB or NDR ID").fill(target.awb);
  await expect(rows).toHaveCount(1);
  await rows.first().click();
  const sheet = page.getByRole("dialog");
  await expect(sheet.getByText("Cash not ready")).toBeVisible();
  await expect(sheet.getByText(/\*{6}\d{4}/)).toBeVisible();
  await sheet.getByRole("button", { name: "Timeline" }).click();
  await expect(sheet.getByText("NDR received")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();

  await page.getByLabel("Search by AWB or NDR ID").fill("NOSUCHAWB");
  await expect(page.getByText("No cases match")).toBeVisible();
});

test("takeover: the agent stays silent, colleagues see who has it, notes stay internal", async ({
  page,
  browser,
}) => {
  const row = await fresh("CUSTOMER_NOT_REACHABLE");
  await signedIn(page, "Fatima");
  await page.goto(`/conversations?view=all&case=${row.id}`);
  await page.getByRole("button", { name: "Take over" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Customer is upset").check();
  await dialog.getByRole("button", { name: "Take over" }).click();
  await expect(page.getByText(/Fatima has been in control/)).toContainText("Customer is upset");

  await page.getByLabel("Message to customer").fill("Hello, this is Fatima from Dellivery.");
  await page.getByRole("button", { name: "Send" }).click();
  const chat = page.getByRole("log");
  await expect(chat.getByText("Hello, this is Fatima")).toBeVisible();

  const customer = await browser.newPage();
  await customer.goto(`/chat/${row.conversation!.id}`);
  await expect(customer.getByText("A person from Dellivery is helping you")).toBeVisible();
  await customer.getByLabel("Type a message").fill("monday morning please");
  await customer.keyboard.press("Enter");
  await expect(customer.getByRole("log").getByText("monday morning please")).toBeVisible();
  await expect(chat.getByText("monday morning please")).toBeVisible();
  await customer.waitForTimeout(1500);
  const during = await detail(row.id);
  expect(during.messages.at(-1).sender).toBe("customer");
  expect(during.actions).toEqual([]);
  await customer.close();

  const colleague = await browser.newPage();
  await signedIn(colleague, "Karan");
  await colleague.goto(`/conversations?view=all&case=${row.id}`);
  await expect(colleague.getByText("Fatima is replying")).toBeVisible();
  await expect(colleague.getByLabel("Message to customer")).toHaveCount(0);
  await colleague.close();

  await page.getByRole("button", { name: "Notes" }).click();
  await page.getByLabel("Add a note").fill("Prefers calls after 6");
  await page.getByRole("button", { name: "Save note" }).click();
  await expect(page.getByRole("complementary").getByText("Prefers calls after 6")).toBeVisible();

  await page.getByRole("button", { name: "Hand back" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Hand back" }).click();
  await expect(page.getByText("The agent is replying", { exact: true })).toBeVisible();
  const after = await detail(row.id);
  expect(after.takeover).toBeNull();
  expect(after.timeline.map((event: { type: string }) => event.type)).toEqual(
    expect.arrayContaining([
      "takeover_started",
      "manual_message",
      "operator_note",
      "takeover_ended",
    ]),
  );
});

test("analytics: periods, sources and honest gaps", async ({ page }) => {
  await signedIn(page);
  await page.goto("/analytics");
  await expect(page.getByText("Not measurable")).toBeVisible();
  await expect(page.getByText("do not predict results with real customers")).toBeVisible();
  await expect(page.getByText("Not entered")).toBeVisible();
  await page.getByRole("button", { name: "Custom" }).click();
  await page.getByLabel("From", { exact: true }).fill("2030-01-01");
  await expect(page.getByText("No case has closed in this period.")).toBeVisible();
  await page.getByRole("button", { name: "Evaluation runs" }).click();
  await expect(page.getByRole("heading", { name: "Outcomes" })).toBeVisible();
});

test("brand settings: preview, warning before switching off, saved and enforced", async ({
  page,
}) => {
  await signedIn(page);
  await page.goto("/brands");
  await page.getByRole("button", { name: /^Plum/ }).click();
  const save = page.getByRole("button", { name: "Save changes" });
  await expect(save).toBeDisabled();
  await page.getByLabel("Formal").check();
  await expect(page.getByText("Dear Karthik,")).toBeVisible();
  await page.getByLabel("Switch to prepaid").uncheck();
  await save.click();
  await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByText("Not saved yet")).toBeVisible();
  await save.click();
  await page.getByRole("dialog").getByRole("button", { name: "Switch off and save" }).click();
  await expect(page.getByText("Plum saved")).toBeVisible();
  await expect(page.getByText(/Changed by Fatima/)).toBeVisible();

  const plum = (await cases("brand=Plum")).find((row) => row.status === "contacted")!;
  const chat = `/api/chat/${plum.conversation!.id}/messages`;
  const reply = await page.request.post(API + chat, { data: { text: "can I pay online?" } });
  expect((await reply.json()).awaiting_yes).toBe(false);

  for (const action of ["New delivery slot", "Address correction", "Return to origin"])
    await page.getByLabel(action).uncheck();
  await expect(page.getByText("Choose at least one action and one language.")).toBeVisible();
  await expect(save).toBeDisabled();
});

test.describe("when the API fails", () => {
  test.use({ expected: /ERR_FAILED|Failed to load resource/ });

  test("the page says so and recovers", async ({ page }) => {
    await signedIn(page);
    await page.route("**/api/v1/metrics**", (route) => route.abort());
    await page.goto("/");
    await expect(page.getByText("This could not be loaded")).toBeVisible();
    await page.unroute("**/api/v1/metrics**");
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(page.getByRole("region", { name: "Key figures" })).toBeVisible();
  });
});
