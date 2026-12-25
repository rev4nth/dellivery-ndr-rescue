import { expect, test as base, type Page } from "@playwright/test";

export const API = "http://127.0.0.1:8020";
export const TOKEN = "e2e-operator-token";
const headers = { "X-Ops-Token": TOKEN };

export type Row = {
  id: string;
  awb: string;
  reason: string;
  status: string;
  brand: string;
  conversation: { id: string; language: string } | null;
};

/** Every test also fails on a page error, a console error or a failed request it did not expect. */
export const test = base.extend<{ expected: RegExp }>({
  expected: [/^$/, { option: true }],
  page: async ({ page, expected }, run) => {
    const problems: string[] = [];
    page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
    page.on("console", (message) => {
      if (message.type() === "error") problems.push(`console: ${message.text()}`);
    });
    page.on("response", (response) => {
      if (response.status() >= 500) problems.push(`${response.status()} ${response.url()}`);
    });
    await run(page);
    expect(problems.filter((line) => !expected.test(line))).toEqual([]);
  },
});
export { expect };

export async function cases(query: string): Promise<Row[]> {
  const response = await fetch(`${API}/api/v1/cases?per_page=100&${query}`, { headers });
  return ((await response.json()) as { data: Row[] }).data;
}

/** A case nobody has replied to yet, so tests do not depend on each other. */
const used = new Set<string>();
export async function fresh(reason: string, language = "en", brand = ""): Promise<Row> {
  const rows = await cases(`reason=${reason}&status=contacted&language=${language}`);
  // Another test changes what the agent may do for Plum, so nobody gets a Plum parcel by chance.
  const row = rows.find((candidate) =>
    brand ? candidate.brand === brand : candidate.brand !== "Plum" && !used.has(candidate.id),
  );
  if (!row) throw new Error(`No fresh ${reason} case in ${language}`);
  used.add(row.id);
  return row;
}

export async function detail(id: string) {
  const response = await fetch(`${API}/api/v1/cases/${id}`, { headers });
  return response.json();
}

export async function signedIn(page: Page, name = "Fatima") {
  await page.addInitScript(
    ([token, operator]) => {
      sessionStorage.setItem("ndr-ops-token", token);
      sessionStorage.setItem("ndr-ops-name", operator);
    },
    [TOKEN, name],
  );
}

/** Names what sticks out, so a failure says where to look. */
export const noSidewaysScroll = async (page: Page) => {
  const wide = await page.evaluate(() =>
    document.documentElement.scrollWidth <= window.innerWidth
      ? []
      : [...document.querySelectorAll("body *")]
          .filter((element) => element.getBoundingClientRect().right > window.innerWidth)
          .map((element) => `${element.tagName} ${element.className} ${element.textContent}`)
          .map((text) => text.slice(0, 120)),
  );
  expect(wide, page.url()).toEqual([]);
};
