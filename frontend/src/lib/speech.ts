/** Thin wrappers over the browser's speech features. Both are missing in some browsers. */

type Recognition = {
  lang: string;
  interimResults: boolean;
  processLocally?: boolean;
  start: () => void;
  abort: () => void;
  onresult: ((event: { results: { transcript: string }[][] }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
};
type RecognitionClass = {
  new (): Recognition;
  available?: (options: { langs: string[]; processLocally: boolean }) => Promise<string>;
};

const recognitionClass = () => {
  const host = window as unknown as Record<string, RecognitionClass | undefined>;
  return host.SpeechRecognition ?? host.webkitSpeechRecognition;
};

export const canListen = () => typeof window !== "undefined" && Boolean(recognitionClass());

export const SPEECH_LANGUAGES: Record<string, string> = {
  en: "en-IN",
  hi: "hi-IN",
  ta: "ta-IN",
};

/** Read text aloud. Resolves when finished, when it fails, or after a generous limit. */
export function speak(text: string, language: string): Promise<void> {
  if (!text || !("speechSynthesis" in window)) return Promise.resolve();
  return new Promise((resolve) => {
    const said = new SpeechSynthesisUtterance(text);
    said.lang = SPEECH_LANGUAGES[language] ?? "en-IN";
    const voices = speechSynthesis
      .getVoices()
      .filter((voice) => voice.lang.replace("_", "-").startsWith(said.lang.slice(0, 2)));
    said.voice = voices.find((voice) => voice.localService) ?? voices[0] ?? null;
    // Some browsers never report the end when no voice is installed.
    const limit = setTimeout(resolve, 3000 + text.length * 110);
    said.onend = said.onerror = () => {
      clearTimeout(limit);
      resolve();
    };
    speechSynthesis.cancel();
    speechSynthesis.speak(said);
  });
}

export type Heard = { text: string } | { problem: "silence" | "blocked" | "stopped" };

/** Listen for one sentence. Uses recognition on the device when the browser offers it. */
export async function listen(language: string, signal: AbortSignal): Promise<Heard> {
  const Engine = recognitionClass();
  if (!Engine) return { problem: "blocked" };
  const lang = SPEECH_LANGUAGES[language] ?? "en-IN";
  const local = await Engine.available?.({ langs: [lang], processLocally: true }).catch(() => "");
  if (signal.aborted) return { problem: "stopped" };
  return new Promise((resolve) => {
    const engine = new Engine();
    engine.lang = lang;
    engine.interimResults = false;
    if (local === "available") engine.processLocally = true;
    let heard: Heard = { problem: "silence" };
    const stop = () => {
      heard = { problem: "stopped" };
      engine.abort();
    };
    signal.addEventListener("abort", stop, { once: true });
    engine.onresult = (event) => {
      const text = event.results[0]?.[0]?.transcript.trim();
      if (text) heard = { text };
    };
    engine.onerror = (event) => {
      if (event.error === "not-allowed" || event.error === "service-not-allowed")
        heard = { problem: "blocked" };
    };
    engine.onend = () => {
      signal.removeEventListener("abort", stop);
      resolve(heard);
    };
    engine.start();
  });
}
