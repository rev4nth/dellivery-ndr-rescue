"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { canListen, listen, speak } from "@/lib/speech";
import { answerCall, endCall } from "@/services/desk";
import type { CustomerChat } from "@/types/desk";

export type CallPhase = "idle" | "speaking" | "listening" | "thinking" | "paused";

const MAX_SILENCES = 2;

/** Runs one call: speak, listen, send, repeat. `send` is the same function the text box uses. */
export function useVoiceCall(
  id: string,
  send: (text: string, voice: boolean) => Promise<CustomerChat | null>,
  refresh: () => Promise<void>,
) {
  const [phase, setPhase] = useState<CallPhase>("idle");
  const [note, setNote] = useState("");
  const language = useRef("en");
  const stop = useRef<AbortController | null>(null);
  const sender = useRef(send);
  useEffect(() => {
    sender.current = send;
  });

  /** Speak a reply, then listen for the next answer until the customer must type or hangs up. */
  const converse = useCallback(async (first: CustomerChat) => {
    stop.current?.abort();
    const control = new AbortController();
    stop.current = control;
    let chat: CustomerChat | null = first;
    let silences = 0;
    while (chat && !control.signal.aborted) {
      setPhase("speaking");
      await speak(chat.speak ?? "", language.current);
      if (control.signal.aborted) return;
      if (chat.closed || chat.with_person) {
        setNote(chat.with_person ? "A person from Dellivery will write to you here." : "");
        return setPhase("paused");
      }
      if (chat.must_type) {
        setNote("Type the address below. Please do not say it aloud.");
        return setPhase("paused");
      }
      if (!canListen()) {
        setNote("This browser cannot listen. Type your answer and I will read mine aloud.");
        return setPhase("paused");
      }
      setNote("");
      setPhase("listening");
      const heard = await listen(language.current, control.signal);
      if (control.signal.aborted) return;
      if ("text" in heard) {
        silences = 0;
        setPhase("thinking");
        chat = await sender.current(heard.text, true);
        if (!chat) setNote("That was not sent. Tap to speak and try again.");
        continue;
      }
      if (heard.problem === "blocked") {
        setNote("The microphone is blocked. Allow it in your browser, or type your answer.");
        return setPhase("paused");
      }
      silences += 1;
      if (silences > MAX_SILENCES) {
        setNote("I could not hear you. Tap to speak, or type your answer.");
        return setPhase("paused");
      }
      chat = { ...chat, speak: "" };
    }
    if (!control.signal.aborted) setPhase("paused");
  }, []);

  const answer = useCallback(
    async (chosen: string) => {
      language.current = chosen;
      setNote("");
      setPhase("thinking");
      try {
        const chat = await answerCall(id, chosen);
        void refresh();
        await converse(chat);
      } catch (cause) {
        setPhase("idle");
        setNote(cause instanceof Error ? cause.message : "The call could not start.");
        await refresh();
      }
    },
    [converse, id, refresh],
  );

  const hangUp = useCallback(async () => {
    stop.current?.abort();
    if ("speechSynthesis" in window) speechSynthesis.cancel();
    setPhase("idle");
    setNote("");
    await endCall(id).catch(() => undefined);
    await refresh();
  }, [id, refresh]);

  /** Leaving the page must silence the voice and release the microphone. */
  useEffect(
    () => () => {
      stop.current?.abort();
      if ("speechSynthesis" in window) speechSynthesis.cancel();
    },
    [],
  );

  const setLanguage = useCallback((next: string) => {
    language.current = next;
  }, []);

  return { phase, note, answer, hangUp, converse, setLanguage };
}
