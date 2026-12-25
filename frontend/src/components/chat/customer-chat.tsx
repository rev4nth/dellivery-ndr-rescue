"use client";

import { SendHorizontal, UserRound } from "lucide-react";
import { useParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { CallPanel } from "@/components/chat/call-panel";
import { MessageList } from "@/components/chat/message-list";
import { chatWords, dateLocale, htmlLang } from "@/components/chat/words";
import { Problem } from "@/components/desk/states";
import { Mark } from "@/components/layout/wordmark";
import { Button } from "@/components/ui/button";
import { usePoll } from "@/hooks/use-poll";
import { useVoiceCall } from "@/hooks/use-voice-call";
import { plainDate, rupees } from "@/lib/format";
import { fetchChat, sendChat } from "@/services/desk";
import type { ChatMessage, CustomerChat as Chat } from "@/types/desk";

export function CustomerChat() {
  const { id } = useParams<{ id: string }>();
  const { data, error, refresh } = usePoll(id, () => fetchChat(id), 4000);
  const [text, setText] = useState("");
  const [sending, setSending] = useState<ChatMessage | null>(null);
  const [problem, setProblem] = useState("");
  const words = chatWords(data?.language);

  const deliver = async (body: string, voice: boolean): Promise<Chat | null> => {
    setSending({ id: "sending", sender: "customer", text: body, at: new Date().toISOString() });
    setProblem("");
    try {
      const chat = await sendChat(id, body, voice);
      await refresh();
      return chat;
    } catch {
      if (!voice) setText(body);
      setProblem(words.notSent);
      return null;
    } finally {
      setSending(null);
    }
  };
  const call = useVoiceCall(id, deliver, refresh);
  const onCall = call.phase !== "idle";

  const submit = async (body: string) => {
    if (!body || sending) return;
    setText("");
    // During a call a typed answer is read back like a spoken one.
    const chat = await deliver(body, onCall);
    if (chat && onCall) void call.converse(chat);
  };
  const send = (event: FormEvent) => {
    event.preventDefault();
    void submit(text.trim());
  };

  const messages = data?.messages ?? [];
  // A poll can return the message before the reply is ready; do not show it twice.
  const arrived =
    sending &&
    messages.some((m) => m.sender === "customer" && m.text === sending.text && m.at >= sending.at);

  return (
    <main
      lang={htmlLang(data?.language)}
      className="mx-auto flex h-dvh max-w-2xl flex-col bg-card sm:border-x sm:border-border"
    >
      <Header chat={data} />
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
        <div className="flex-1 p-4">
          <Problem error={error} retry={refresh} />
        </div>
      ) : (
        <MessageList
          messages={sending && !arrived ? [...messages, sending] : messages}
          mine="customer"
          typing={sending && !data?.with_person ? words.typing : undefined}
          sent={words.sent}
          sending={words.sending}
          locale={dateLocale(data?.language)}
        />
      )}
      {data?.closed || data?.read_only ? (
        <p className="border-t border-border p-4 text-center text-sm text-muted-foreground">
          {data.closed
            ? words.closed
            : "This is an evaluation chat. Replies go through the evaluation API."}
        </p>
      ) : data ? (
        <footer className="border-t border-border px-3 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          {problem ? (
            <p role="alert" className="mb-2 px-1 text-sm text-critical">
              {problem}
            </p>
          ) : null}
          {data.awaiting_yes && !sending ? (
            <div className="mb-3 grid grid-cols-2 gap-2">
              <Button className="h-11 text-base" onClick={() => void submit(words.yes)}>
                {words.yes}
              </Button>
              <Button
                variant="outline"
                className="h-11 text-base"
                onClick={() => void submit(words.no)}
              >
                {words.no}
              </Button>
            </div>
          ) : null}
          <form onSubmit={send} className="flex gap-2">
            <input
              aria-label={words.placeholder}
              name="message"
              autoComplete="off"
              enterKeyHint="send"
              maxLength={2000}
              className="h-11 min-w-0 flex-1 rounded-lg border border-input bg-card px-3.5 text-base outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/30"
              placeholder={words.placeholder}
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
            <Button
              type="submit"
              aria-label={words.send}
              className="size-11"
              disabled={Boolean(sending) || !text.trim()}
            >
              <SendHorizontal aria-hidden />
            </Button>
          </form>
          <p className="mt-2 text-center text-[0.8125rem] text-muted-foreground">{words.stop}</p>
        </footer>
      ) : null}
    </main>
  );
}

/** What this chat is about, so nobody has to scroll up to check the parcel. */
function Header({ chat }: { chat?: Chat }) {
  const words = chatWords(chat?.language);
  const next = chat?.next_attempt;
  const status = !chat
    ? ""
    : chat.returning
      ? words.returning
      : next
        ? words.booked(
            plainDate(next.date, dateLocale(chat.language)),
            words.slots[next.slot] ?? next.slot,
          )
        : "";
  return (
    <header className="border-b border-border">
      <div className="flex items-center gap-3 px-4 py-3">
        <Mark className="size-9" />
        <div className="min-w-0 flex-1">
          <h1 className="truncate leading-6 font-semibold">
            {chat ? words.delivery(chat.brand) : "Dellivery"}
          </h1>
          {chat ? (
            <p className="figures truncate text-sm text-muted-foreground">
              {[chat.item, chat.returning ? "" : words.pay(rupees(chat.amount, 0))]
                .filter(Boolean)
                .join(", ")}
            </p>
          ) : null}
        </div>
      </div>
      {status ? (
        <p
          className={`figures px-4 py-2 text-sm font-medium ${chat?.returning ? "bg-muted" : "bg-good-soft text-good"}`}
        >
          {status}
        </p>
      ) : null}
      {chat?.with_person ? (
        <p className="flex items-center gap-2 bg-accent-soft px-4 py-2 text-sm text-primary">
          <UserRound aria-hidden className="size-4" /> {words.person}
        </p>
      ) : null}
    </header>
  );
}
