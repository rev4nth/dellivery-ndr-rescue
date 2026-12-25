import { defineConfig, devices } from "@playwright/test";

/**
 * Browser tests against an isolated copy of the platform: SQLite, an in-memory TMS and no model.
 * They never touch production. Build once with `npm run build:e2e`, then `npm run test:e2e`.
 * Set E2E_CHANNEL="" to use Playwright's own Chromium instead of the installed Chrome.
 */
const channel = process.env.E2E_CHANNEL ?? "chrome";
const python = process.platform === "win32" ? ".venv\\Scripts\\python" : ".venv/bin/python";

export default defineConfig({
  testDir: "tests/e2e",
  outputDir: "test-results",
  timeout: 45_000,
  expect: { timeout: 10_000 },
  // The journeys share one server and change its data, so they run in order.
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:3020",
    ...devices["Desktop Chrome"],
    channel: channel || undefined,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: `${python} -m tests.e2e.server --port 8020`,
      cwd: "../backend",
      url: "http://127.0.0.1:8020/health",
      timeout: 90_000,
      reuseExistingServer: !process.env.CI,
    },
    {
      command: "node tests/tools/serve.mjs",
      url: "http://127.0.0.1:3020",
      timeout: 60_000,
      reuseExistingServer: !process.env.CI,
    },
  ],
});
