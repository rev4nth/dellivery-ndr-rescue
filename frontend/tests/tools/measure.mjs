/**
 * Page weight and speed on a mid-range phone: 4x slower CPU, 9 Mbit/s, 85 ms delay.
 *   WEB_URL=http://127.0.0.1:3020 node tests/tools/measure.mjs
 */
import { chromium } from "@playwright/test";

const web = process.env.WEB_URL ?? "http://127.0.0.1:3020";
const api = process.env.API_URL ?? "http://127.0.0.1:8020";
const token = "e2e-operator-token";
const answer = await fetch(`${api}/api/v1/cases?replied=true`, {
  headers: { "X-Ops-Token": token },
});
const [row] = (await answer.json()).data;
const browser = await chromium.launch({ channel: "chrome" });
const median = (values) => values.sort((a, b) => a - b)[Math.floor(values.length / 2)];

for (const [name, path] of [
  ["overview", "/"],
  ["cases", "/cases"],
  ["conversation", `/conversations?case=${row.id}`],
  ["customer chat", `/chat/${row.conversation.id}`],
]) {
  const runs = [];
  for (let run = 0; run < 3; run += 1) {
    const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const page = await context.newPage();
    await page.addInitScript((value) => {
      sessionStorage.setItem("ndr-ops-token", value);
      sessionStorage.setItem("ndr-ops-name", "Fatima");
      new PerformanceObserver((list) => {
        window.lcp = list.getEntries().at(-1).startTime;
      }).observe({ type: "largest-contentful-paint", buffered: true });
      new PerformanceObserver((list) => {
        for (const entry of list.getEntries())
          if (!entry.hadRecentInput) window.cls = (window.cls ?? 0) + entry.value;
      }).observe({ type: "layout-shift", buffered: true });
    }, token);
    const cdp = await context.newCDPSession(page);
    await cdp.send("Network.enable");
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    await cdp.send("Network.emulateNetworkConditions", {
      offline: false,
      latency: 85,
      downloadThroughput: (9 * 1024 * 1024) / 8,
      uploadThroughput: (1.5 * 1024 * 1024) / 8,
    });
    let bytes = 0;
    cdp.on("Network.loadingFinished", (event) => (bytes += event.encodedDataLength));
    await page.goto(web + path);
    await page.waitForFunction(() => !document.querySelector("[data-slot=skeleton]"));
    await page.waitForTimeout(1200);
    runs.push(
      await page
        .evaluate(() => ({ lcp: window.lcp ?? 0, cls: window.cls ?? 0 }))
        .then((v) => ({
          ...v,
          bytes,
        })),
    );
    await context.close();
  }
  console.log(
    `${name}: largest paint ${(median(runs.map((r) => r.lcp)) / 1000).toFixed(2)} s, ` +
      `layout shift ${median(runs.map((r) => r.cls)).toFixed(3)}, ` +
      `transferred ${Math.round(median(runs.map((r) => r.bytes)) / 1024)} KB`,
  );
}
await browser.close();
