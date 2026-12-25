import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ago,
  eventDetail,
  indiaDay,
  label,
  lasting,
  minutes,
  olderThan,
  percent,
  plainDate,
  rupees,
} from "@/lib/format";

beforeEach(() => vi.useFakeTimers({ now: new Date("2026-12-25T20:00:00Z") }));
afterEach(() => vi.useRealTimers());

describe("times", () => {
  it("counts back from now", () => {
    expect(ago("2026-12-25T19:59:40Z")).toBe("just now");
    expect(ago("2026-12-25T19:48:00Z")).toBe("12 min ago");
    expect(ago(null)).toBe("never");
    expect(lasting("2026-12-25T17:00:00Z")).toBe("3 h");
    expect(lasting("2026-12-25T19:59:50Z")).toBe("under 1 min");
  });
  it("uses the Indian calendar, where it is already the 26th", () => {
    expect(indiaDay()).toBe("2026-12-26");
    expect(indiaDay(-6)).toBe("2026-12-20");
  });
  it("treats a missing time as old", () => {
    expect(olderThan(null, 10)).toBe(true);
    expect(olderThan("2026-12-25T19:55:00Z", 10)).toBe(false);
  });
  it("names days in the customer's language", () => {
    expect(plainDate("2026-12-28")).toContain("Mon");
    expect(plainDate("2026-12-28", "hi-IN")).toMatch(/सोम/);
    expect(plainDate("2026-12-28", "ta-IN")).toMatch(/திங்/);
  });
});

describe("figures", () => {
  it("never turns missing data into a number", () => {
    expect(percent(null)).toBe("No data yet");
    expect(minutes(null)).toBe("No data yet");
    expect(percent(0)).toBe("0%");
  });
  it("groups rupees the Indian way", () => expect(rupees(123456, 0)).toBe("₹1,23,456"));
});

describe("timeline text", () => {
  it("says when the TMS needed several tries", () => {
    const detail = { action: "reattempt", note: "confirmed by read-back", attempts: 3 };
    expect(eventDetail("tms_action_succeeded", detail)).toBe(
      "New delivery slot: confirmed by read-back, after 3 tries",
    );
  });
  it("says when Gemini did not answer", () => {
    const detail = { intent: "reschedule", language: "en", source: "rules", fallback: true };
    expect(eventDetail("intent_detected", detail)).toContain("Gemini did not answer");
  });
  it("shows unknown codes as words, not as code", () =>
    expect(label({}, "SOME_NEW_STATUS")).toBe("Some new status"));
});
