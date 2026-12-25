/** Build the console for the isolated test server into .next-e2e, beside any running `next dev`. */
import { spawnSync } from "node:child_process";
import { cpSync, readFileSync, writeFileSync } from "node:fs";

// `next build` rewrites these two for the folder it builds into; put them back afterwards.
const kept = ["tsconfig.json", "next-env.d.ts"].flatMap((file) => {
  try {
    return [[file, readFileSync(file)]];
  } catch {
    return [];
  }
});
const { status } = spawnSync("npx", ["next", "build"], {
  stdio: "inherit",
  shell: true,
  env: { ...process.env, NEXT_DIST_DIR: ".next-e2e", NEXT_PUBLIC_API_URL: "http://127.0.0.1:8020" },
});
for (const [file, content] of kept) writeFileSync(file, content);
if (status === 0) {
  cpSync(".next-e2e/static", ".next-e2e/standalone/.next-e2e/static", { recursive: true });
  cpSync("public", ".next-e2e/standalone/public", { recursive: true });
}
process.exit(status ?? 1);
