"use client";

import { ArrowLeft, Bot, ExternalLink, Info, Phone, SendHorizontal, UserRound } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { MessageList } from "@/components/chat/message-list";
import { CaseFacts } from "@/components/desk/case-facts";
import { Empty, FIELD, Loading, Problem } from "@/components/desk/states";
import { StatusChip } from "@/components/desk/status-chip";
import { TakeOverDialog } from "@/components/desk/take-over-dialog";
import { Timeline } from "@/components/desk/timeline";
import { Button, buttonVariants } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { Segmented } from "@/components/ui/segmented";
import { useNotify } from "@/components/ui/toaster";
import { usePoll } from "@/hooks/use-poll";
import { useOperator } from "@/hooks/use-session";
import { ACTIONS, escalation, label, LANGUAGES, lasting, plainDate, when } from "@/lib/format";
import { addNote, callCustomer, fetchCase, release, sendManual, takeOver } from "@/services/desk";
import type { CaseDetail } from "@/types/desk";

type Refresh = () => Promise<void>;

export function CaseWorkspace({ caseId, back }: { caseId: string; back: string }) {
  const { data, error, refresh } = usePoll(caseId, () => fetchCase(caseId), 4000);
  const [details, setDetails] = useState(false);
  if (error && !data)
    return (
      <div className="p-4">
        <Problem error={error} retry={refresh} />
      </div>
    );
  if (!data)
    return (
      <div className="p-4">
        <Loading />
      </div>
    );
  return (
    <div className="grid h-full min-h-0 grid-cols-[minmax(0,1fr)] xl:grid-cols-[minmax(0,1fr)_23rem]">
      <ChatPanel
        detail={data}
        refresh={refresh}
        back={back}
        stale={Boolean(error)}
        onDetails={() => setDetails(true)}
      />
      <aside
        aria-label="Case details"
        className="hidden min-h-0 overflow-y-auto border-l border-border xl:block"
      >
        <Context detail={data} refresh={refresh} />
      </aside>
      <Modal open={details} onOpenChange={setDetails} side="right" title={data.customer}>
        <Context detail={data} refresh={refresh} />
      </Modal>
    </div>
  );
}

function ChatPanel({
  detail,
  refresh,
  back,
  stale,
  onDetails,
}: {
  detail: CaseDetail;
  refresh: Refresh;
  back: string;
  stale: boolean;
  onDetails: () => void;
}) {
  const chat = detail.conversation;
  return (
    <section aria-label="Chat" className="flex min-h-0 flex-col">
      <header className="flex items-start gap-3 border-b border-border px-4 py-3">
        <Link
          href={back}
          aria-label="Back to the list"
          className={buttonVariants({
            variant: "ghost",
            size: "icon-lg",
            className: "-ml-2 lg:hidden",
          })}
        >
          <ArrowLeft aria-hidden />
        </Link>
        <div className="min-w-0 flex-1">
          <h2 className="truncate font-semibold">
            {detail.customer}
            <span className="font-normal text-muted-foreground">, {detail.brand}</span>
          </h2>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
            <StatusChip status={detail.status} />
            {chat ? <span>{label(LANGUAGES, chat.language)}</span> : null}
            {chat?.last_intent ? (
              <span>Last intent: {label({}, chat.last_intent).toLowerCase()}</span>
            ) : null}
          </p>
        </div>
        {chat ? (
          <a
            href={`/chat/${chat.id}`}
            target="_blank"
            rel="noreferrer"
            title="See what the customer sees"
            className={buttonVariants({
              variant: "outline",
              size: "lg",
              className: "max-sm:size-9 max-sm:px-0",
            })}
          >
            <ExternalLink aria-hidden />
            <span className="max-sm:sr-only">Customer view</span>
          </a>
        ) : null}
        <Button
          variant="outline"
          size="icon-lg"
          className="xl:hidden"
          aria-label="Case details"
          onClick={onDetails}
        >
          <Info aria-hidden />
        </Button>
      </header>
      <Situation detail={detail} stale={stale} />
      {chat ? (
        <MessageList messages={detail.messages} mine="desk" />
      ) : (
        <div className="flex-1">
          <Empty title="Not contacted yet">The first message is sent by the worker.</Empty>
        </div>
      )}
      {chat ? <Controls detail={detail} refresh={refresh} /> : null}
    </section>
  );
}

/** One line that answers "what is this conversation waiting for?". */
function Situation({ detail, stale }: { detail: CaseDetail; stale: boolean }) {
  const { collected, actions, takeover } = detail;
  const last = actions[actions.length - 1];
  const slot = [collected.date ? plainDate(collected.date) : "", collected.slot]
    .filter(Boolean)
    .join(", ");
  let tone = "bg-muted text-foreground";
  let text = "";
  if (stale) {
    tone = "bg-warning-soft text-warning";
    text = "Connection problem. This chat may be out of date.";
  } else if (takeover) {
    tone = "bg-accent-soft text-primary";
    text = `${takeover.actor} has been in control for ${lasting(takeover.started_at)}${takeover.reason ? `: ${takeover.reason}` : ""}`;
  } else if (detail.status === "escalated") {
    tone = "bg-critical-soft text-critical";
    text = `Needs a person. ${escalation(detail.escalation_reason)}`;
  } else if (last && last.status !== "succeeded") {
    tone = "bg-warning-soft text-warning";
    text = `${label(ACTIONS, last.type)} is not confirmed by the TMS`;
  } else if (collected.pending.length) {
    const what = collected.pending.map((step) => label(ACTIONS, step).toLowerCase()).join(" and ");
    text = `Waiting for the customer's yes: ${what}${collected.pending.includes("reattempt") && slot ? ` for ${slot}` : ""}`;
  }
  if (!text) return null;
  return (
    <p role="status" className={`px-4 py-2 text-sm font-medium ${tone}`}>
      {text}
    </p>
  );
}

function Controls({ detail, refresh }: { detail: CaseDetail; refresh: Refresh }) {
  const me = useOperator() || "Operator";
  const notify = useNotify();
  const [asking, setAsking] = useState(false);
  const [confirming, setConfirming] = useState<"release" | "call" | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const chat = detail.conversation;
  if (!chat) return null;
  const owner = detail.takeover?.actor;

  const run = async (work: () => Promise<void>, done: string) => {
    setBusy(true);
    try {
      await work();
      if (done) notify.done(done);
      return true;
    } catch (cause) {
      notify.failed(cause);
      return false;
    } finally {
      await refresh();
      setBusy(false);
    }
  };
  const send = async (event: FormEvent) => {
    event.preventDefault();
    const body = text.trim();
    if (body && (await run(() => sendManual(chat.id, me, body), ""))) setText("");
  };

  if (detail.opted_out)
    return (
      <p className="border-t border-border px-4 py-4 text-sm text-muted-foreground">
        This customer opted out. No one can message or call them.
      </p>
    );
  return (
    <footer className="border-t border-border p-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
      {owner === me ? (
        <form onSubmit={send} className="flex gap-2">
          <input
            aria-label="Message to customer"
            autoComplete="off"
            className={`${FIELD} h-11 min-w-0 flex-1`}
            placeholder="Write to the customer"
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <Button type="submit" className="h-11 px-4" disabled={busy || !text.trim()}>
            <SendHorizontal aria-hidden />
            <span className="max-sm:sr-only">Send</span>
          </Button>
          <Button
            type="button"
            variant="outline"
            className="h-11 px-4"
            disabled={busy}
            onClick={() => setConfirming("release")}
          >
            Hand back
          </Button>
        </form>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <p className="mr-auto flex items-center gap-2 text-sm text-muted-foreground max-sm:w-full">
            {owner ? (
              <UserRound aria-hidden className="size-4" />
            ) : (
              <Bot aria-hidden className="size-4" />
            )}
            {owner ? `${owner} is replying` : "The agent is replying"}
          </p>
          {owner ? (
            <Button
              variant="outline"
              size="lg"
              disabled={busy}
              onClick={() => setConfirming("release")}
            >
              Hand back to the agent
            </Button>
          ) : (
            <>
              {detail.status === "rto_confirmed" ? null : (
                <Button
                  variant="outline"
                  className="h-10 px-3 max-sm:flex-1"
                  disabled={busy}
                  onClick={() => setConfirming("call")}
                >
                  <Phone aria-hidden /> Simulated call
                </Button>
              )}
              <Button
                className="h-10 px-4 max-sm:flex-1"
                disabled={busy}
                onClick={() => setAsking(true)}
              >
                Take over
              </Button>
            </>
          )}
        </div>
      )}
      <TakeOverDialog
        open={asking}
        onOpenChange={setAsking}
        onConfirm={(reason) =>
          run(() => takeOver(chat.id, me, reason), "You are in control. The agent will not reply.")
        }
      />
      <Modal
        open={confirming !== null}
        onOpenChange={() => setConfirming(null)}
        title={confirming === "call" ? "Start a simulated call?" : "Hand back to the agent?"}
        description={
          confirming === "call"
            ? "It rings for five minutes on the customer's chat page and uses their browser's voice. No phone number is dialled."
            : "The agent will answer the customer's next message."
        }
        footer={
          <>
            <Button variant="outline" size="lg" onClick={() => setConfirming(null)}>
              Cancel
            </Button>
            <Button
              size="lg"
              className="px-3"
              disabled={busy}
              onClick={async () => {
                const calling = confirming === "call";
                setConfirming(null);
                await (calling
                  ? run(() => callCustomer(chat.id, me), "Ringing on the customer's chat page")
                  : run(() => release(chat.id, me), "The agent is replying again"));
              }}
            >
              {confirming === "call" ? "Start the call" : "Hand back"}
            </Button>
          </>
        }
      />
    </footer>
  );
}

function Context({ detail, refresh }: { detail: CaseDetail; refresh: Refresh }) {
  const [view, setView] = useState<"details" | "timeline" | "notes">("details");
  const notes = detail.timeline.filter((event) => event.type === "operator_note");
  return (
    <div className="p-4">
      <Segmented
        label="Case information"
        className="mb-5 w-fit"
        value={view}
        onChange={setView}
        options={[
          { value: "details", name: "Details" },
          { value: "timeline", name: "Timeline" },
          { value: "notes", name: "Notes", count: notes.length || undefined },
        ]}
      />
      {view === "details" ? (
        <CaseFacts detail={detail} />
      ) : view === "timeline" ? (
        <Timeline events={detail.timeline} />
      ) : (
        <Notes detail={detail} notes={notes} refresh={refresh} />
      )}
    </div>
  );
}

function Notes({
  detail,
  notes,
  refresh,
}: {
  detail: CaseDetail;
  notes: CaseDetail["timeline"];
  refresh: Refresh;
}) {
  const me = useOperator() || "Operator";
  const notify = useNotify();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const chat = detail.conversation;
  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (!chat || !text.trim()) return;
    setBusy(true);
    try {
      await addNote(chat.id, me, text.trim());
      setText("");
      await refresh();
    } catch (cause) {
      notify.failed(cause, "The note was not saved");
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-5 text-sm">
      {chat ? (
        <form onSubmit={save}>
          <label htmlFor="note" className="font-medium">
            Add a note
          </label>
          <textarea
            id="note"
            rows={3}
            maxLength={2000}
            className={`${FIELD} mt-1.5 h-auto w-full py-2`}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <div className="mt-2 flex items-center justify-between gap-3">
            <p className="text-muted-foreground">Only the desk sees notes.</p>
            <Button type="submit" size="lg" className="px-3" disabled={busy || !text.trim()}>
              Save note
            </Button>
          </div>
        </form>
      ) : null}
      {notes.length ? (
        <ul className="divide-y divide-border border-t border-border">
          {[...notes].reverse().map((note) => (
            <li key={note.id} className="py-3">
              <p className="whitespace-pre-line">{String(note.detail.text ?? "")}</p>
              <p className="mt-1 text-muted-foreground">
                {String(note.detail.actor ?? "")}, {when(note.at)}
              </p>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
