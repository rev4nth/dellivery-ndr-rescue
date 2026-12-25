import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, expect, it, vi } from "vitest";

import { MessageList } from "@/components/chat/message-list";
import { chatWords } from "@/components/chat/words";
import { TakeOverDialog } from "@/components/desk/take-over-dialog";
import { Timeline } from "@/components/desk/timeline";
import { Trend } from "@/components/desk/trend";
import type { ChatMessage, TimelineEvent } from "@/types/desk";

beforeAll(() => {
  Element.prototype.scrollTo = () => undefined;
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
});
afterEach(cleanup);

const at = "2026-12-25T10:00:00Z";
const message = (id: string, sender: ChatMessage["sender"], text: string): ChatMessage => ({
  id,
  sender,
  text,
  at,
});

it("shows customer text as text, never as HTML", () => {
  const { container } = render(
    <MessageList
      mine="desk"
      messages={[message("1", "customer", "<img src=x onerror=alert(1)>")]}
    />,
  );
  expect(container.querySelector("img")).toBeNull();
  expect(screen.getByText(/<img src=x/)).toBeTruthy();
});

it("links only web addresses", () => {
  render(
    <MessageList
      mine="customer"
      messages={[message("1", "agent", "Pay: https://pay.example/1 or javascript:alert(1)")]}
    />,
  );
  const links = screen.getAllByRole("link");
  expect(links.map((link) => link.getAttribute("href"))).toEqual(["https://pay.example/1"]);
});

it("marks a message as sending until it has arrived", () => {
  render(<MessageList mine="customer" messages={[message("sending", "customer", "hi")]} />);
  expect(screen.getByLabelText("Sending")).toBeTruthy();
  expect(screen.queryByLabelText("Sent")).toBeNull();
});

it("filters the timeline", async () => {
  const event = (id: string, type: string): TimelineEvent => ({ id, type, detail: {}, at });
  render(
    <Timeline events={[event("1", "customer_replied"), event("2", "tms_action_succeeded")]} />,
  );
  await userEvent.click(screen.getByRole("button", { name: "TMS" }));
  expect(screen.queryByText("Customer replied")).toBeNull();
  expect(screen.getByText("TMS confirmed")).toBeTruthy();
});

it("gives the trend as a table for screen readers", () => {
  const point = { at, contacted: 5, rescued: 1, closed: 0, escalated: 0 };
  render(<Trend trend={{ unit: "hour", points: [point] }} />);
  const row = within(screen.getByRole("table")).getAllByRole("row")[1];
  expect(
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent),
  ).toEqual(["5", "1", "0"]);
  expect(screen.getByText("None yet")).toBeTruthy();
});

it("takeover needs a reason and stays open when it fails", async () => {
  const confirm = vi.fn(async () => false);
  const change = vi.fn();
  render(<TakeOverDialog open onOpenChange={change} onConfirm={confirm} />);
  await userEvent.click(screen.getByLabelText("Something else"));
  const button = screen.getByRole<HTMLButtonElement>("button", { name: "Take over" });
  expect(button.disabled).toBe(true);
  await userEvent.type(screen.getByLabelText("Your reason"), "Wrong parcel");
  await userEvent.click(button);
  expect(confirm).toHaveBeenCalledWith("Wrong parcel");
  expect(change).not.toHaveBeenCalledWith(false);
});

it("every chat language has every phrase", () => {
  const keys = Object.keys(chatWords("en")).sort();
  for (const language of ["hi", "hinglish", "ta"]) {
    const words = chatWords(language);
    expect(Object.keys(words).sort()).toEqual(keys);
    if (language !== "hinglish") expect(words.stop).not.toBe(chatWords("en").stop);
    expect(words.stop).toContain("STOP");
  }
});
