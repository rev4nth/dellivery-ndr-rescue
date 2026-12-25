"use client";

import { Check, CheckCheck, Clock } from "lucide-react";
import { useEffect, useRef } from "react";

import { clock, plainDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { ChatMessage } from "@/types/desk";

const NAMES = { agent: "Agent", human: "Operator", customer: "Customer" };

function Linked({ text }: { text: string }) {
  return text.split(/(https?:\/\/\S+)/).map((part, index) =>
    index % 2 ? (
      <a
        key={index}
        href={part}
        target="_blank"
        rel="noreferrer"
        className="break-all underline underline-offset-2"
      >
        {part}
      </a>
    ) : (
      part
    ),
  );
}

const day = (at: string) => new Date(at).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });

/** `mine` decides which side sits on the right: the desk sees itself there, so does the customer. */
export function MessageList({
  messages,
  mine,
  typing,
  sent = "Sent",
  sending = "Sending",
  personName = "Dellivery",
  locale,
}: {
  messages: ChatMessage[];
  mine: "desk" | "customer";
  /** Text to show while an answer is on its way. */
  typing?: string;
  sent?: string;
  sending?: string;
  personName?: string;
  locale?: string;
}) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight });
  }, [messages.length, typing]);
  const lastOwn = messages.findLastIndex((message) => message.sender === "customer");

  return (
    <div
      ref={box}
      role="log"
      aria-label="Messages"
      tabIndex={0}
      className="min-h-0 flex-1 overflow-y-auto bg-background p-4 outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
    >
      <div className="mx-auto max-w-3xl space-y-2">
        {messages.map((message, index) => {
          const own = (message.sender === "customer") === (mine === "customer");
          const before = messages[index - 1];
          const grouped = before?.sender === message.sender && day(before.at) === day(message.at);
          const name =
            mine === "desk" ? NAMES[message.sender] : message.sender === "human" ? personName : "";
          return (
            <div key={message.id}>
              {!before || day(before.at) !== day(message.at) ? (
                <p className="figures py-3 text-center text-[0.8125rem] text-muted-foreground">
                  {plainDate(day(message.at), locale)}
                </p>
              ) : null}
              <div className={cn("flex", own && "justify-end", !grouped && before && "pt-2")}>
                <div
                  className={cn(
                    "max-w-[85%] rounded-xl px-3.5 py-2 text-[0.9375rem] leading-relaxed whitespace-pre-line sm:max-w-[75%]",
                    message.sender === "customer" && mine === "desk" && "bg-card",
                    mine === "desk" && message.sender === "agent" && "bg-accent-soft",
                    message.sender === "human" &&
                      (mine === "desk" ? "bg-primary text-primary-foreground" : "bg-card"),
                    mine === "customer" && message.sender === "agent" && "bg-card",
                    mine === "customer" &&
                      message.sender === "customer" &&
                      "bg-primary text-primary-foreground",
                    !grouped && (own ? "rounded-tr-sm" : "rounded-tl-sm"),
                  )}
                >
                  <Linked text={message.text} />
                  <span className="figures mt-1 flex items-center justify-end gap-1.5 text-[0.8125rem] opacity-80">
                    {[name, message.voice ? "call" : "", clock(message.at)]
                      .filter(Boolean)
                      .join(", ")}
                    {mine === "customer" && message.sender === "customer" ? (
                      message.id === "sending" ? (
                        <Clock aria-label={sending} className="size-3.5" />
                      ) : index < lastOwn || index < messages.length - 1 ? (
                        <CheckCheck aria-label={sent} className="size-4" />
                      ) : (
                        <Check aria-label={sent} className="size-3.5" />
                      )
                    ) : null}
                  </span>
                </div>
              </div>
            </div>
          );
        })}
        {typing ? (
          <p
            role="status"
            className="flex w-fit items-center gap-2 rounded-xl rounded-tl-sm bg-card px-3.5 py-2.5 text-sm text-muted-foreground"
          >
            <span aria-hidden className="flex gap-1">
              {[0, 150, 300].map((delay) => (
                <span
                  key={delay}
                  className="size-1.5 animate-pulse rounded-full bg-muted-foreground"
                  style={{ animationDelay: `${delay}ms` }}
                />
              ))}
            </span>
            {typing}
          </p>
        ) : null}
      </div>
    </div>
  );
}
