"use client";

import { Store } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Empty, FIELD, Loading, Panel, Problem } from "@/components/desk/states";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { useNotify } from "@/components/ui/toaster";
import { usePoll } from "@/hooks/use-poll";
import { useOperator } from "@/hooks/use-session";
import { ACTIONS, label, LANGUAGES, number, TONES, when } from "@/lib/format";
import { cn } from "@/lib/utils";
import { fetchBrands, saveBrand } from "@/services/desk";
import type { BrandSettings } from "@/types/desk";

const ACTION_KEYS = ["reattempt", "address_update", "prepaid", "rto"];
const SAMPLE: Record<string, [string, string]> = {
  standard: ["Hi Karthik,", ""],
  friendly: ["Hey Karthik,", "Happy to help!"],
  formal: ["Dear Karthik,", "Thank you for your cooperation."],
};

export function Brands() {
  const { data, error, refresh } = usePoll("brands", fetchBrands, 30000);
  const [chosen, setChosen] = useState("");
  const current = data?.find((row) => row.brand === chosen) ?? data?.[0];
  return (
    <>
      <PageHeader title="Brand settings" description="How the agent speaks and what it may do" />
      {error && !data ? (
        <Problem error={error} retry={refresh} />
      ) : !data ? (
        <Loading />
      ) : !current ? (
        <Empty icon={Store} title="No brands yet">
          Brands appear after the first NDR poll.
        </Empty>
      ) : (
        <div className="grid items-start gap-5 lg:grid-cols-[17rem_minmax(0,1fr)]">
          <select
            aria-label="Brand"
            className={`${FIELD} h-11 w-full lg:hidden`}
            value={current.brand}
            onChange={(event) => setChosen(event.target.value)}
          >
            {data.map((row) => (
              <option key={row.brand}>{row.brand}</option>
            ))}
          </select>
          <ul
            aria-label="Brands"
            className="hidden divide-y divide-border overflow-hidden rounded-lg border border-border bg-card lg:block"
          >
            {data.map((row) => {
              const active = row.brand === current.brand;
              return (
                <li key={row.brand}>
                  <button
                    type="button"
                    aria-current={active ? "true" : undefined}
                    onClick={() => setChosen(row.brand)}
                    className={cn(
                      "w-full border-l-[3px] px-4 py-2.5 text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
                      active
                        ? "border-l-primary bg-accent-soft"
                        : "border-l-transparent hover:bg-muted/60",
                    )}
                  >
                    <span className="block font-medium">{row.brand}</span>
                    <span className="figures block text-muted-foreground">
                      {number(row.cases)} cases, {row.changed_at ? "customised" : "defaults"}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
          <Editor key={current.brand} saved={current} refresh={refresh} />
        </div>
      )}
    </>
  );
}

const same = (a: string[], b: string[]) => a.length === b.length && a.every((x) => b.includes(x));

function Editor({ saved, refresh }: { saved: BrandSettings; refresh: () => Promise<void> }) {
  const me = useOperator() || "Operator";
  const notify = useNotify();
  const [tone, setTone] = useState(saved.tone);
  const [actions, setActions] = useState(saved.actions);
  const [languages, setLanguages] = useState(saved.languages);
  const [voice, setVoice] = useState(saved.voice_call);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);

  const changed =
    tone !== saved.tone ||
    voice !== saved.voice_call ||
    !same(actions, saved.actions) ||
    !same(languages, saved.languages);
  const missing = !actions.length || !languages.length;
  const removed = saved.actions.filter((action) => !actions.includes(action));

  const save = async () => {
    setAsking(false);
    setBusy(true);
    try {
      await saveBrand({ brand: saved.brand, tone, actions, languages, voice_call: voice }, me);
      await refresh();
      notify.done(`${saved.brand} saved`, "The agent uses this from its next message.");
    } catch (cause) {
      notify.failed(cause, "The settings were not saved");
    } finally {
      setBusy(false);
    }
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (removed.length) setAsking(true);
    else void save();
  };
  const reset = () => {
    setTone(saved.tone);
    setActions(saved.actions);
    setLanguages(saved.languages);
    setVoice(saved.voice_call);
  };
  const [greeting, closing] = SAMPLE[tone] ?? SAMPLE.standard;

  return (
    <Panel
      title={saved.brand}
      note={
        saved.changed_at
          ? `Changed by ${saved.changed_by}, ${when(saved.changed_at)}`
          : "Uses the defaults"
      }
    >
      <form onSubmit={submit} className="text-sm">
        <Section
          title="Tone"
          note="Changes the greeting and the last line, never the facts in between."
        >
          <div className="grid gap-5 md:grid-cols-[10rem_minmax(0,1fr)]">
            <div>
              {Object.entries(TONES).map(([key, name]) => (
                <label key={key} className="flex min-h-9 items-center gap-2.5">
                  <input
                    type="radio"
                    name="tone"
                    className="size-4 accent-primary"
                    checked={tone === key}
                    onChange={() => setTone(key)}
                  />
                  {name}
                </label>
              ))}
            </div>
            <figure>
              <figcaption className="mb-1.5 text-muted-foreground">Example</figcaption>
              <p className="max-w-md rounded-lg rounded-tl-sm bg-muted px-3.5 py-2.5">
                <strong className="font-medium">{greeting}</strong> this is Dellivery about your{" "}
                {saved.brand} order. Our courier came by but couldn&apos;t reach you.
                {closing ? (
                  <>
                    <span className="text-muted-foreground"> … </span>
                    <strong className="font-medium">{closing}</strong>
                  </>
                ) : null}
              </p>
            </figure>
          </div>
        </Section>
        <Section
          title="What the agent may do"
          note="Anything switched off goes to the desk. Without online payment, the agent asks for cash. STOP always works."
        >
          <Checks keys={ACTION_KEYS} names={ACTIONS} chosen={actions} change={setActions} />
        </Section>
        <Section
          title="Reply languages"
          note="Customers who write in another language get the closest one selected."
        >
          <Checks
            keys={Object.keys(LANGUAGES)}
            names={LANGUAGES}
            chosen={languages}
            change={setLanguages}
          />
        </Section>
        <Section
          title="Simulated voice call"
          note="Rings once on the customer's chat page when the reminder stays unanswered, before the case goes to the desk. No phone is dialled."
        >
          <label className="flex min-h-9 items-center gap-2.5">
            <input
              type="checkbox"
              className="size-4 accent-primary"
              checked={voice}
              onChange={(event) => setVoice(event.target.checked)}
            />
            Call customers who do not answer the reminder
          </label>
        </Section>
        <div className="flex flex-wrap items-center gap-2 border-t border-border pt-4">
          <Button type="submit" size="lg" className="px-4" disabled={busy || missing || !changed}>
            Save changes
          </Button>
          <Button variant="ghost" size="lg" disabled={busy || !changed} onClick={reset}>
            Undo
          </Button>
          <p role="status" className={missing ? "text-critical" : "text-muted-foreground"}>
            {missing
              ? "Choose at least one action and one language."
              : changed
                ? "Not saved yet"
                : ""}
          </p>
        </div>
      </form>
      <Modal
        open={asking}
        onOpenChange={setAsking}
        title={`Switch off ${removed.map((action) => label(ACTIONS, action).toLowerCase()).join(" and ")}?`}
        description={`The agent stops doing this for ${saved.brand} at once, also in conversations that are already running.`}
        footer={
          <>
            <Button variant="outline" size="lg" onClick={() => setAsking(false)}>
              Cancel
            </Button>
            <Button size="lg" className="px-3" onClick={() => void save()}>
              Switch off and save
            </Button>
          </>
        }
      />
    </Panel>
  );
}

function Section({
  title,
  note,
  children,
}: {
  title: string;
  note: string;
  children: React.ReactNode;
}) {
  return (
    <fieldset className="border-t border-border py-5 first:border-t-0 first:pt-1">
      <legend className="float-left w-full font-medium">{title}</legend>
      <p className="mb-3 max-w-prose text-muted-foreground">{note}</p>
      {children}
    </fieldset>
  );
}

function Checks({
  keys,
  names,
  chosen,
  change,
}: {
  keys: string[];
  names: Record<string, string>;
  chosen: string[];
  change: (next: string[]) => void;
}) {
  return (
    <div className="flex flex-wrap gap-x-7">
      {keys.map((key) => (
        <label key={key} className="flex min-h-9 items-center gap-2.5">
          <input
            type="checkbox"
            className="size-4 accent-primary"
            checked={chosen.includes(key)}
            onChange={(event) =>
              change(event.target.checked ? [...chosen, key] : chosen.filter((k) => k !== key))
            }
          />
          {label(names, key)}
        </label>
      ))}
    </div>
  );
}
