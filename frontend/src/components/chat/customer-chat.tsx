"use client";

import { useParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { CallPanel } from "@/components/chat/call-panel";
import { MessageList } from "@/components/chat/message-list";
import { FIELD } from "@/components/desk/states";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/hooks/use-poll";
import { useVoiceCall } from "@/hooks/use-voice-call";
import { fetchChat, sendChat } from "@/services/desk";
import type { ChatMessage, CustomerChat as Chat } from "@/types/desk";

export function CustomerChat() {
  const { id } = useParams<{ id: string }>();
  const { data, error, refresh } = usePoll(id, () => fetchChat(id), 4000);
  const [text, setText] = useState("");
  const [sending, setSending] = useState<ChatMessage | null>(null);
  const [problem, setProblem] = useState("");

  const deliver = async (body: string, voice: boolean): Promise<Chat | null> => {
    setSending({ id: "sending", sender: "customer", text: body, at: new Date().toISOString() });
    setProblem("");
    try {
      const chat = await sendChat(id, body, voice);
      await refresh();
      return chat;
    } catch (cause) {
      if (!voice) setText(body);
      setProblem(
        cause instanceof Error ? cause.message : "Your message was not sent. Please try again.",
      );
      return null;
    } finally {
      setSending(null);
    }
  };
  const call = useVoiceCall(id, deliver, refresh);
  const onCall = call.phase !== "idle";

  const send = async (event: FormEvent) => {
    event.preventDefault();
    const body = text.trim();
    if (!body || sending) return;
    setText("");
    // During a call a typed answer is read back like a spoken one.
    const chat = await deliver(body, onCall);
    if (chat && onCall) void call.converse(chat);
  };

  const messages = data?.messages ?? [];
  // A poll can return the message before the reply is ready; do not show it twice.
  const arrived =
    sending &&
    messages.some((m) => m.sender === "customer" && m.text === sending.text && m.at >= sending.at);
  return (
    <main className="mx-auto flex h-dvh max-w-lg flex-col border-x border-border bg-card">
      <header className="bg-sidebar px-4 py-3 text-sidebar-foreground">
        <h1 className="font-semibold">Dellivery</h1>
        <p className="text-sm text-sidebar-foreground/75">
          {data ? `Your ${data.brand} delivery` : "Delivery help"}
        </p>
      </header>
      {data && (data.call || onCall) ? (
        <CallPanel
          key={data.call?.id ?? "call"}
          brand={data.brand}
          ringing={data.call?.status === "ringing"}
          mustType={Boolean(data.must_type)}
          phase={call.phase === "idle" && data.call?.status === "answered" ? "paused" : call.phase}
          note={call.note}
          startLanguage={data.language}
          onAnswer={(language) => void call.answer(language)}
          onLanguage={call.setLanguage}
          onTalk={(language) => {
            call.setLanguage(language);
            void call.converse({ ...data, speak: "" });
          }}
          onEnd={() => void call.hangUp()}
        />
      ) : null}
      {error && !data ? (
        <p role="alert" className="flex-1 p-6 text-center text-sm">
          {error.message}
        </p>
      ) : (
        <MessageList
          messages={sending && !arrived ? [...messages, sending] : messages}
          mine="customer"
          typing={Boolean(sending) && !data?.with_person}
        />
      )}
      {problem ? (
        <p role="alert" className="px-4 pb-2 text-sm text-critical">
          {problem}
        </p>
      ) : null}
      {data?.closed || data?.read_only ? (
        <p className="border-t border-border p-4 text-center text-sm text-muted-foreground">
          {data.closed
            ? "You opted out, so this chat is closed."
            : "This is an evaluation chat and cannot be replied to here."}
        </p>
      ) : (
        <form onSubmit={send} className="flex gap-2 border-t border-border p-3">
          <input
            aria-label="Your message"
            autoComplete="off"
            className={`${FIELD} h-11 flex-1 text-base`}
            placeholder="Message"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <Button type="submit" className="h-11 px-5" disabled={Boolean(sending) || !text.trim()}>
            Send
          </Button>
        </form>
      )}
    </main>
  );
}
