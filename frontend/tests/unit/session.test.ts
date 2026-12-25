import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { getOperator, getOpsToken, sessionEnded, signIn, signOut } from "@/lib/session";
import { apiGet, ApiError } from "@/services/api-client";

const answer = (status: number, body: unknown = {}) =>
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(status === 204 ? null : JSON.stringify(body), { status })),
  );
const sent = () => vi.mocked(fetch).mock.calls[0][1]?.headers as Record<string, string>;

beforeEach(() => signIn("secret", "Fatima"));
afterEach(() => {
  signOut();
  vi.unstubAllGlobals();
});

it("sends the token to the desk API only", async () => {
  answer(200);
  await apiGet("/api/v1/cases");
  expect(sent()["X-Ops-Token"]).toBe("secret");
  answer(200);
  await apiGet("/api/chat/some-id");
  expect(sent()["X-Ops-Token"]).toBeUndefined();
});

it("never puts the token in the address", async () => {
  answer(200);
  await apiGet("/api/v1/cases?q=1");
  expect(String(vi.mocked(fetch).mock.calls[0][0])).not.toContain("secret");
});

it("ends the session when the token is refused", async () => {
  answer(401, { error: { message: "Operator token is missing or wrong" } });
  await expect(apiGet("/api/v1/cases")).rejects.toMatchObject({ status: 401 });
  expect([getOpsToken(), getOperator(), sessionEnded()]).toEqual(["", "", true]);
});

it("keeps the session while a new token is being checked", async () => {
  answer(401);
  await expect(apiGet("/api/v1/worker", "typo")).rejects.toBeInstanceOf(ApiError);
  expect(getOpsToken()).toBe("secret");
});

it("explains a lost connection and too many requests", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Promise.reject(new TypeError("failed"))),
  );
  await expect(apiGet("/health")).rejects.toThrow("not reachable");
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("<html>", { status: 429 })),
  );
  await expect(apiGet("/health")).rejects.toThrow("Too many requests");
});
