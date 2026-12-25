import type { ReactNode } from "react";

import { ACTIONS, label, LANGUAGES, plainDate, REASONS, rupees, when } from "@/lib/format";
import type { CaseDetail } from "@/types/desk";

const TMS_STATUS = {
  NDR: "NDR open",
  RTO_CONFIRMED: "Return confirmed",
  REATTEMPT_SCHEDULED: "Re-attempt booked",
};
const PAYMENT: Record<string, string> = {
  COD: "Cash",
  PREPAID_PENDING: "Online, not paid yet",
  PREPAID: "Paid online",
};

export function Rows({ title, rows }: { title: string; rows: [string, ReactNode][] }) {
  return (
    <section>
      <h3 className="text-sm font-semibold">{title}</h3>
      <dl className="mt-2 grid grid-cols-[8rem_minmax(0,1fr)] gap-x-3 gap-y-2 text-sm">
        {rows.map(([name, value]) => (
          <div key={name} className="contents">
            <dt className="text-muted-foreground">{name}</dt>
            <dd className="break-words">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export function CaseFacts({ detail }: { detail: CaseDetail }) {
  const { shipment, collected, conversation } = detail;
  const { address } = shipment;
  const wanted = [collected.date ? plainDate(collected.date) : "", collected.slot ?? ""]
    .filter(Boolean)
    .join(", ");
  const known: [string, ReactNode][] = conversation
    ? [
        ["Language", label(LANGUAGES, conversation.language)],
        ["Last intent", label({}, conversation.last_intent) || "No reply yet"],
        ["Conversation", label({}, conversation.state)],
        ...(wanted ? [["Wants", wanted] as [string, string]] : []),
        ...(Object.keys(collected.address).length
          ? [
              [
                "New address",
                ["line1", "landmark", "city", "pincode"]
                  .map((part) => collected.address[part])
                  .filter(Boolean)
                  .join(", "),
              ] as [string, string],
            ]
          : []),
      ]
    : [];
  return (
    <div className="space-y-6">
      <Rows
        title="Shipment"
        rows={[
          [
            "AWB",
            <span key="awb" className="font-mono">
              {detail.awb}
            </span>,
          ],
          ["Brand", detail.brand],
          ["Item", shipment.items.map((item) => item.name).join(", ") || "Not given"],
          [
            "Payment",
            `${rupees(detail.cod_amount, 0)}, ${PAYMENT[detail.payment_mode] ?? detail.payment_mode}`,
          ],
          [
            "Address",
            [address.line1, address.landmark, address.city, address.pincode]
              .filter(Boolean)
              .join(", "),
          ],
          ["TMS status", label(TMS_STATUS, detail.tms_status)],
          [
            "Next attempt",
            shipment.next_attempt
              ? `${plainDate(shipment.next_attempt.date)}, ${shipment.next_attempt.slot}`
              : "Not booked",
          ],
        ]}
      />
      <Rows
        title="Failed delivery"
        rows={[
          ["Reason", label(REASONS, detail.reason)],
          ["Courier note", detail.courier_remark],
          ["Attempt", `Number ${detail.attempt_no}, ${when(detail.attempted_at)}`],
          [
            "Phone",
            <span key="phone" className="figures">
              {detail.phone}
            </span>,
          ],
        ]}
      />
      {known.length ? <Rows title="What the agent knows" rows={known} /> : null}
      <Writes actions={detail.actions} />
    </div>
  );
}

const WRITE: Record<string, [string, string]> = {
  succeeded: ["Confirmed", "text-good"],
  failed: ["Rejected", "text-critical"],
  unknown: ["Not confirmed", "text-warning"],
  pending: ["In progress", "text-muted-foreground"],
};

function Writes({ actions }: { actions: CaseDetail["actions"] }) {
  return (
    <section>
      <h3 className="text-sm font-semibold">TMS updates</h3>
      {actions.length ? (
        <ul className="mt-2 divide-y divide-border text-sm">
          {actions.map((action) => {
            const [text, tone] = WRITE[action.status] ?? [action.status, ""];
            return (
              <li key={action.id} className="py-2 first:pt-0">
                <span className="flex justify-between gap-3">
                  {label(ACTIONS, action.type)}
                  <span className={`font-medium ${tone}`}>{text}</span>
                </span>
                {action.error ? (
                  <span className="block text-muted-foreground">{action.error}</span>
                ) : null}
                <details className="text-muted-foreground">
                  <summary className="w-fit rounded-sm text-[0.8125rem] underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50">
                    Idempotency key
                  </summary>
                  <span className="font-mono text-[0.8125rem] break-all">
                    {action.idempotency_key}
                  </span>
                </details>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-muted-foreground">
          Nothing has been written to the TMS for this case.
        </p>
      )}
    </section>
  );
}
