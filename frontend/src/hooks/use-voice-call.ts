"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { canListen, listen, speak } from "@/lib/speech";
import { answerCall, endCall } from "@/services/desk";
import type { CustomerChat } from "@/types/desk";

export type CallPhase = "idle" | "speaking" | "listening" | "thinking" | "paused" | "ended";

/** How long "Call ended" stays on screen. */
const ENDED_MS = 4000;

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

  /** The call is over: say so for a moment, then put the panel away. */
  const finish = useCallback(async () => {
    setNote("");
    setPhase("ended");
    await refresh();
    setTimeout(() => setPhase((now) => (now === "ended" ? "idle" : now)), ENDED_MS);
  }, [refresh]);

  /** Speak a reply, then listen for the next answer until someone says goodbye. */
  const converse = useCallback(
    async (first: CustomerChat) => {
      stop.current?.abort();
      const control = new AbortController();
      stop.current = control;
      let chat: CustomerChat | null = first;
      let silences = 0;
      let call = first.call;
      while (chat && !control.signal.aborted) {
        setPhase("speaking");
        await speak(chat.speak ?? "", language.current);
        if (control.signal.aborted) return;
        if (chat.end_call || chat.closed) return finish();
        call = chat.call ?? call;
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
        // Silence: ask once whether the customer is there, then say goodbye and hang up.
        silences += 1;
        if (silences === 1 && call?.still_there) {
          chat = { ...chat, speak: call.still_there };
          continue;
        }
        setPhase("speaking");
        await speak(call?.goodbye ?? "", language.current);
        if (control.signal.aborted) return;
        await endCall(id).catch(() => undefined);
        return finish();
      }
      if (!control.signal.aborted) setPhase("paused");
    },
    [finish, id],
  );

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
