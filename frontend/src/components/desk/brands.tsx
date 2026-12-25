"use client";

import { useState, type FormEvent } from "react";

import { FIELD, Panel, Problem } from "@/components/desk/states";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { usePoll } from "@/hooks/use-poll";
import { ACTIONS, label, LANGUAGES, number, TONES, when } from "@/lib/format";
import { cn } from "@/lib/utils";
import { fetchBrands, saveBrand } from "@/services/desk";
import type { BrandSettings } from "@/types/desk";

const ACTION_KEYS = ["reattempt", "address_update", "prepaid", "rto"];
const TONE_NOTES: Record<string, string> = {
  standard: "Starts with “Hi Karthik,”",
  friendly: "Starts with “Hey Karthik,” and ends with “Happy to help!”",
  formal: "Starts with “Dear Karthik,” and ends with “Thank you for your cooperation.”",
};

export function Brands() {
  const { data, error, refresh } = usePoll("brands", fetchBrands, 30000);
  const [chosen, setChosen] = useState("");
  if (error && !data) return <Problem error={error} retry={refresh} />;
  if (!data) return <Skeleton className="h-96 w-full" />;
  const current = data.find((row) => row.brand === chosen) ?? data[0];
  if (!current)
    return <p className="text-sm text-muted-foreground">Brands appear after the first NDR poll.</p>;

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[18rem_minmax(0,1fr)]">
      <ul
        aria-label="Brands"
        className="divide-y divide-border rounded-md border border-border bg-card"
      >
        {data.map((row) => (
          <li key={row.brand}>
            <button
              type="button"
              aria-current={row.brand === current.brand}
              onClick={() => setChosen(row.brand)}
              className={cn(
                "w-full px-4 py-2.5 text-left outline-none focus-visible:ring-3 focus-visible:ring-ring/40",
                row.brand === current.brand ? "bg-muted" : "hover:bg-muted/60",
              )}
            >
              <span className="block text-sm font-medium">{row.brand}</span>
              <span className="block text-sm text-muted-foreground">
                {number(row.cases)} cases, {row.changed_at ? "customised" : "defaults"}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <Editor key={current.brand} saved={current} refresh={refresh} />
    </div>
  );
}

function Editor({ saved, refresh }: { saved: BrandSettings; refresh: () => Promise<void> }) {
  const [tone, setTone] = useState(saved.tone);
  const [actions, setActions] = useState(saved.actions);
  const [languages, setLanguages] = useState(saved.languages);
  const [voice, setVoice] = useState(saved.voice_call);
  const [actor, setActor] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setResult(null);
    try {
      const change = { brand: saved.brand, tone, actions, languages, voice_call: voice };
      await saveBrand(change, actor.trim());
      await refresh();
      setResult({ ok: true, text: "Saved. The agent uses this from its next message." });
    } catch (cause) {
      setResult({ ok: false, text: cause instanceof Error ? cause.message : "Not saved" });
    } finally {
      setBusy(false);
    }
  };
  const missing = !actions.length || !languages.length;

  return (
    <Panel
      title={saved.brand}
      note={
        saved.changed_at
          ? `Changed by ${saved.changed_by}, ${when(saved.changed_at)}`
          : "Uses the defaults"
      }
    >
      <form onSubmit={submit} className="max-w-2xl space-y-6 text-sm">
        <fieldset>
          <legend className="mb-2 font-medium">Tone</legend>
          {Object.entries(TONES).map(([key, name]) => (
            <label key={key} className="flex items-baseline gap-2.5 py-1">
              <input
                type="radio"
                name="tone"
                checked={tone === key}
                onChange={() => setTone(key)}
              />
              <span>
                {name}
                <span className="block text-muted-foreground">{TONE_NOTES[key]}</span>
              </span>
            </label>
          ))}
        </fieldset>
        <Checks
          title="What the agent may do"
          note="Anything switched off goes to the desk. Without prepaid, the agent asks for cash instead. STOP always works."
          keys={ACTION_KEYS}
          names={ACTIONS}
          chosen={actions}
          change={setActions}
        />
        <Checks
          title="Reply languages"
          note="Customers who write in another language get the closest one selected here."
          keys={Object.keys(LANGUAGES)}
          names={LANGUAGES}
          chosen={languages}
          change={setLanguages}
        />
        <fieldset>
          <legend className="mb-2 font-medium">Voice call</legend>
          <label className="flex items-baseline gap-2.5 py-1">
            <input type="checkbox" checked={voice} onChange={(e) => setVoice(e.target.checked)} />
            <span>
              Call customers who do not answer the reminder
              <span className="block text-muted-foreground">
                One call in the web chat before the case goes to the desk.
              </span>
            </span>
          </label>
        </fieldset>
        <div className="flex flex-wrap items-center gap-2 border-t border-border pt-4">
          <input
            aria-label="Your name"
            className={`${FIELD} w-44`}
            placeholder="Your name"
            value={actor}
            onChange={(e) => setActor(e.target.value)}
          />
          <Button type="submit" size="lg" disabled={busy || missing || !actor.trim()}>
            Save
          </Button>
          <p role="status" className={result && !result.ok ? "text-critical" : ""}>
            {missing ? "Choose at least one action and one language." : result?.text}
          </p>
        </div>
      </form>
    </Panel>
  );
}

function Checks({
  title,
  note,
  keys,
  names,
  chosen,
  change,
}: {
  title: string;
  note: string;
  keys: string[];
  names: Record<string, string>;
  chosen: string[];
  change: (next: string[]) => void;
}) {
  return (
    <fieldset>
      <legend className="font-medium">{title}</legend>
      <p className="mt-0.5 mb-2 text-muted-foreground">{note}</p>
      <div className="flex flex-wrap gap-x-6 gap-y-1">
        {keys.map((key) => (
          <label key={key} className="flex items-center gap-2.5 py-1">
            <input
              type="checkbox"
              checked={chosen.includes(key)}
              onChange={(e) =>
                change(e.target.checked ? [...chosen, key] : chosen.filter((k) => k !== key))
              }
            />
            {label(names, key)}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
