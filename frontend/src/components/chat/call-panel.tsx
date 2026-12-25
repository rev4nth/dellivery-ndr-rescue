"use client";

import { Mic, Phone, PhoneOff } from "lucide-react";
import { useState } from "react";

import { FIELD } from "@/components/desk/states";
import { Button } from "@/components/ui/button";
import type { CallPhase } from "@/hooks/use-voice-call";

const LANGUAGES = [
  ["en", "English"],
  ["hi", "हिन्दी"],
  ["ta", "தமிழ்"],
];
const PHASES: Record<CallPhase, string> = {
  idle: "",
  speaking: "Dellivery is speaking",
  listening: "Listening. Speak now",
  thinking: "One moment",
  paused: "Waiting for you",
  ended: "Call ended",
};

export function CallPanel({
  brand,
  ringing,
  mustType,
  phase,
  note,
  startLanguage,
  onAnswer,
  onLanguage,
  onTalk,
  onEnd,
}: {
  brand: string;
  ringing: boolean;
  mustType: boolean;
  phase: CallPhase;
  note: string;
  startLanguage: string;
  onAnswer: (language: string) => void;
  onLanguage: (language: string) => void;
  onTalk: (language: string) => void;
  onEnd: () => void;
}) {
  // Spoken Hinglish is recognised best as Hindi.
  const [language, setLanguage] = useState(startLanguage === "hinglish" ? "hi" : startLanguage);
  const waiting = ringing && phase === "idle";
  return (
    <section
      aria-label="Simulated voice call"
      className="space-y-3 border-b border-border bg-accent-soft px-4 py-3"
    >
      <div className="flex items-center justify-between gap-3">
        <p role="status" className="flex items-center gap-2 font-medium">
          {phase === "listening" ? (
            <Mic aria-hidden className="size-4 shrink-0 motion-safe:animate-pulse" />
          ) : (
            <Phone aria-hidden className="size-4 shrink-0" />
          )}
          {waiting ? `Incoming call about your ${brand} delivery` : PHASES[phase]}
        </p>
        <select
          aria-label="Call language"
          className={`${FIELD} shrink-0 text-foreground`}
          value={language}
          onChange={(event) => {
            setLanguage(event.target.value);
            onLanguage(event.target.value);
          }}
        >
          {LANGUAGES.map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <p className="w-fit rounded-md bg-warning-soft px-2 py-0.5 text-sm text-warning">
        Simulated call in your browser. This is not a phone call.
      </p>
      {note ? <p className="text-sm">{note}</p> : null}
      <div className="flex flex-wrap gap-2">
        {waiting ? (
          <Button className="h-11 px-5" onClick={() => onAnswer(language)}>
            <Phone aria-hidden /> Answer
          </Button>
        ) : null}
        {phase === "paused" && !mustType ? (
          <Button className="h-11 px-5" onClick={() => onTalk(language)}>
            <Mic aria-hidden /> Tap to speak
          </Button>
        ) : null}
        {phase === "ended" ? null : (
          <Button variant="outline" className="h-11 px-5" onClick={onEnd}>
            <PhoneOff aria-hidden /> {waiting ? "Decline" : "End call"}
          </Button>
        )}
      </div>
      {waiting ? (
        <p className="text-sm">
          Your browser will ask to use the microphone. It turns speech into text, which may happen
          online. Do not say your address or phone number.
        </p>
      ) : null}
    </section>
  );
}
