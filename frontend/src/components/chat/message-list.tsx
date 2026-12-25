"use client";

import { useEffect, useRef } from "react";

import { clock } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { ChatMessage } from "@/types/desk";

const NAMES = { agent: "Agent", human: "Desk", customer: "Customer" };

function Linked({ text }: { text: string }) {
  return text.split(/(https?:\/\/\S+)/).map((part, index) =>
    index % 2 ? (
      <a key={index} href={part} target="_blank" rel="noreferrer" className="break-all underline">
        {part}
      </a>
    ) : (
      part
    ),
  );
}

/** `mine` decides which side sits on the right: the desk sees itself there, so does the customer. */
export function MessageList({
  messages,
  mine,
  typing,
}: {
  messages: ChatMessage[];
  mine: "desk" | "customer";
  typing?: boolean;
}) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight });
  }, [messages.length, typing]);

  return (
    <div ref={box} aria-live="polite" className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
      {messages.map((message) => {
        const own = (message.sender === "customer") === (mine === "customer");
        const name =
          mine === "desk"
            ? NAMES[message.sender]
            : message.sender === "human"
              ? "Dellivery operations"
              : "";
        return (
          <div key={message.id} className={cn("flex", own && "justify-end")}>
            <div
              className={cn(
                "max-w-[85%] rounded-lg px-3 py-2 text-[0.9375rem] leading-relaxed whitespace-pre-line sm:max-w-[75%]",
                own ? "bg-[#dcebfd] text-[#10233b]" : "bg-muted text-foreground",
              )}
            >
              <Linked text={message.text} />
              <span className="mt-1 block text-xs text-muted-foreground">
                {name ? `${name}, ` : ""}
                {message.voice ? "on the call, " : ""}
                {clock(message.at)}
              </span>
            </div>
          </div>
        );
      })}
      {typing ? <p className="text-sm text-muted-foreground">Dellivery is typing…</p> : null}
    </div>
  );
}
