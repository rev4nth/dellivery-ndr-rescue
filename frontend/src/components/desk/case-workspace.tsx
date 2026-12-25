"use client";

import { ExternalLink, Phone } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";

import { MessageList } from "@/components/chat/message-list";
import { FIELD, Notice, Problem } from "@/components/desk/states";
import { StatusChip } from "@/components/desk/status-chip";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { usePoll } from "@/hooks/use-poll";
import {
  ACTIONS,
  escalation,
  eventDetail,
  eventName,
  label,
  LANGUAGES,
  plainDate,
  REASONS,
  rupees,
  when,
} from "@/lib/format";
import { callCustomer, fetchCase, release, sendManual, takeOver } from "@/services/desk";
import type { CaseDetail } from "@/types/desk";

export function CaseWorkspace({ caseId }: { caseId: string }) {
  const { data, error, refresh } = usePoll(caseId, () => fetchCase(caseId), 4000);
  if (error && !data) return <Problem error={error} retry={refresh} />;
  if (!data) return <Skeleton className="h-full min-h-96" />;
  return (
    <div className="grid min-h-0 gap-4 xl:grid-cols-[minmax(0,1fr)_21rem]">
      <ChatPanel detail={data} refresh={refresh} />
      <Facts detail={data} />
    </div>
  );
}

function ChatPanel({ detail, refresh }: { detail: CaseDetail; refresh: () => Promise<void> }) {
  const [actor, setActor] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const chat = detail.conversation;
  const taken = Boolean(chat?.human_takeover);
  const operator = actor.trim() || "Desk operator";

  const run = async (work: () => Promise<void>) => {
    setBusy(true);
    setProblem("");
    try {
      await work();
      await refresh();
    } catch (cause) {
      setProblem(cause instanceof Error ? cause.message : "That did not work");
    } finally {
      setBusy(false);
    }
  };
  const send = (event: FormEvent) => {
    event.preventDefault();
    if (!chat || !text.trim()) return;
    void run(async () => {
      await sendManual(chat.id, operator, text.trim());
      setText("");
    });
  };

  return (
    <section
      aria-label="Chat"
      className="flex min-h-[28rem] flex-col rounded-md border border-border bg-card xl:min-h-0"
    >
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
        <div>
          <h3 className="font-semibold">
            {detail.customer}{" "}
            <span className="font-mono text-sm font-normal text-muted-foreground">
              {detail.awb}
            </span>
          </h3>
          <p className="flex flex-wrap items-center gap-x-3 text-sm text-muted-foreground">
            <StatusChip status={detail.status} />
            {detail.status === "escalated" ? escalation(detail.escalation_reason) : null}
          </p>
        </div>
        {chat ? (
          <a
            href={`/chat/${chat.id}`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 text-sm text-primary underline-offset-4 hover:underline"
          >
            Open customer chat <ExternalLink aria-hidden className="size-3.5" />
          </a>
        ) : null}
      </header>
      {chat ? (
        <MessageList messages={detail.messages} mine="desk" />
      ) : (
        <Notice>This customer has not been contacted yet.</Notice>
      )}
      {chat ? (
        <footer className="space-y-2 border-t border-border p-3">
          {problem ? (
            <p role="alert" className="text-sm text-critical">
              {problem}
            </p>
          ) : null}
          {detail.opted_out ? (
            <p className="text-sm text-muted-foreground">
              This customer opted out. No one can message them.
            </p>
          ) : taken ? (
            <>
              <form onSubmit={send} className="flex gap-2">
                <input
                  aria-label="Message to customer"
                  className={`${FIELD} flex-1`}
                  placeholder="Write to the customer"
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                />
                <Button type="submit" size="lg" disabled={busy || !text.trim()}>
                  Send
                </Button>
              </form>
              <div className="flex items-center justify-between gap-2 text-sm text-muted-foreground">
                You are in control. The agent will not reply.
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => void run(() => release(chat.id, operator))}
                >
                  Return to agent
                </Button>
              </div>
            </>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <input
                aria-label="Your name"
                className={`${FIELD} w-44`}
                placeholder="Your name"
                value={actor}
                onChange={(e) => setActor(e.target.value)}
              />
              <Button
                size="lg"
                disabled={busy}
                onClick={() => void run(() => takeOver(chat.id, operator))}
              >
                Take over
              </Button>
              {detail.status === "rto_confirmed" ? null : (
                <Button
                  size="lg"
                  variant="outline"
                  disabled={busy}
                  onClick={() => void run(() => callCustomer(chat.id, operator))}
                >
                  <Phone aria-hidden /> Have the agent call
                </Button>
              )}
              <p className="text-sm text-muted-foreground">
                The agent stops replying while you are in control.
              </p>
            </div>
          )}
        </footer>
      ) : null}
    </section>
  );
}

function Row({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-1.5">
      <dt className="shrink-0 text-muted-foreground">{name}</dt>
      <dd className="min-w-0 text-right break-words">{children}</dd>
    </div>
  );
}

function Facts({ detail }: { detail: CaseDetail }) {
  const { shipment, collected, conversation } = detail;
  const { address } = shipment;
  const wanted = [collected.date ? plainDate(collected.date) : "", collected.slot ?? ""]
    .filter(Boolean)
    .join(", ");
  return (
    <aside className="min-h-0 space-y-4 overflow-y-auto text-sm">
      <section className="rounded-md border border-border bg-card px-4 py-3">
        <h3 className="mb-1 font-semibold">Shipment</h3>
        <dl className="divide-y divide-border">
          <Row name="Order">{`${detail.brand}, ${shipment.items.map((i) => i.name).join(", ")}`}</Row>
          <Row name="Failed because">{label(REASONS, detail.reason)}</Row>
          <Row name="Courier note">{detail.courier_remark}</Row>
          <Row name="Payment">{`${detail.payment_mode === "COD" ? "Cash" : "Prepaid, payment pending"}, ${rupees(detail.cod_amount, 0)}`}</Row>
          <Row name="Address">
            {[address.line1, address.landmark, address.city, address.pincode]
              .filter(Boolean)
              .join(", ")}
          </Row>
          <Row name="Next attempt">
            {shipment.next_attempt
              ? `${plainDate(shipment.next_attempt.date)}, ${shipment.next_attempt.slot}`
              : "Not booked"}
          </Row>
          <Row name="TMS status">
            {label({ NDR: "NDR open", RTO_CONFIRMED: "Return confirmed" }, detail.tms_status)}
          </Row>
        </dl>
      </section>
      {conversation ? (
        <section className="rounded-md border border-border bg-card px-4 py-3">
          <h3 className="mb-1 font-semibold">What the agent knows</h3>
          <dl className="divide-y divide-border">
            <Row name="Language">{label(LANGUAGES, conversation.language)}</Row>
            <Row name="Last intent">{label({}, conversation.last_intent) || "No reply yet"}</Row>
            <Row name="State">{label({}, conversation.state)}</Row>
            {wanted ? <Row name="Wants">{wanted}</Row> : null}
            {Object.keys(collected.address).length ? (
              <Row name="New address">{Object.values(collected.address).join(", ")}</Row>
            ) : null}
            {collected.pending.length ? (
              <Row name="Waiting for a yes on">
                {collected.pending.map((p) => label(ACTIONS, p)).join(", ")}
              </Row>
            ) : null}
          </dl>
        </section>
      ) : null}
      {detail.actions.length ? (
        <section className="rounded-md border border-border bg-card px-4 py-3">
          <h3 className="mb-2 font-semibold">TMS writes</h3>
          <ul className="space-y-3">
            {detail.actions.map((action) => (
              <li key={action.id}>
                <span className="flex justify-between gap-2">
                  {label(ACTIONS, action.type)}
                  <span className={action.status === "succeeded" ? "" : "text-critical"}>
                    {label({}, action.status)}
                  </span>
                </span>
                <span className="block font-mono text-xs break-all text-muted-foreground">
                  {action.idempotency_key}
                </span>
                {action.error ? (
                  <span className="block text-muted-foreground">{action.error}</span>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <section className="rounded-md border border-border bg-card px-4 py-3">
        <h3 className="mb-2 font-semibold">Timeline</h3>
        <ol className="space-y-3 border-l border-input pl-4">
          {detail.timeline.map((event) => (
            <li key={event.id} className="relative">
              <span
                aria-hidden
                className={`absolute top-1.5 -left-[1.3rem] size-2 rounded-full ${event.type === "tms_action_succeeded" ? "bg-good" : event.type === "escalated" ? "bg-critical" : "bg-input"}`}
              />
              <span className="flex justify-between gap-2">
                <span className="font-medium">{eventName(event.type)}</span>
                <time className="shrink-0 text-muted-foreground">{when(event.at)}</time>
              </span>
              <span className="text-muted-foreground">{eventDetail(event.type, event.detail)}</span>
            </li>
          ))}
        </ol>
      </section>
    </aside>
  );
}
