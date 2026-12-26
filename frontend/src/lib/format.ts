export const REASONS: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: "Not reachable",
  ADDRESS_ISSUE: "Address issue",
  FUTURE_DELIVERY_REQUESTED: "Asked for later",
  CUSTOMER_REFUSED: "Refused",
  COD_NOT_READY: "Cash not ready",
};
export const LANGUAGES: Record<string, string> = {
  en: "English",
  hi: "Hindi",
  hinglish: "Hinglish",
  ta: "Tamil",
};
export const STATUSES: Record<string, string> = {
  outreach_queued: "Queued",
  contacted: "Contacted",
  in_conversation: "In conversation",
  resolved: "Rescued",
  rto_confirmed: "Returning",
  escalated: "Needs the desk",
  opted_out: "Opted out",
  closed: "Closed politely",
};
export const ACTIONS: Record<string, string> = {
  reattempt: "New delivery slot",
  address_update: "Address correction",
  prepaid: "Switch to prepaid",
  rto: "Return to origin",
  opt_out: "Opt-out",
};
export const TONES: Record<string, string> = {
  standard: "Standard",
  friendly: "Friendly",
  formal: "Formal",
};
export const ESCALATIONS: Record<string, string> = {
  no_reply_after_call: "No reply after the reminder and a call",
  opted_out: "Opted out earlier",
  not_allowed_for_brand: "Not allowed by the brand's settings",
  no_reply_after_reminder: "No reply after the reminder",
  customer_asked_for_person: "Customer asked for a person",
  not_understood: "Agent could not understand",
  wants_parcel_after_rto: "Wants the parcel after a return was booked",
  pincode_check_unavailable: "Pincode check unavailable",
  opt_out_not_confirmed_in_tms: "Opt-out not confirmed in the TMS",
};
const EVENTS: Record<string, string> = {
  ndr_received: "NDR received",
  outreach_sent: "First message sent",
  customer_replied: "Customer replied",
  intent_detected: "Intent detected",
  validation: "Rules checked",
  tms_action_requested: "Sent to the TMS",
  tms_action_succeeded: "TMS confirmed",
  tms_action_failed: "TMS rejected",
  tms_action_unknown: "TMS outcome unknown",
  reminder_sent: "Reminder sent",
  escalated: "Handed to the desk",
  case_closed: "Case closed",
  takeover_started: "Desk took over",
  takeover_ended: "Returned to the agent",
  manual_message: "Desk message sent",
  operator_note: "Note",
  outreach_skipped: "Not contacted",
  call_started: "Voice call placed",
  call_answered: "Call answered",
  call_completed: "Call ended",
  call_missed: "Call not answered",
  call_declined: "Call declined",
  ai_reply_suppressed: "Agent reply held back",
};

const spaced = (value: string) => {
  const text = value.replaceAll("_", " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
};

export const label = (map: Record<string, string>, key: string | null | undefined) =>
  key ? (map[key] ?? spaced(key)) : "";
export const escalation = (key: string | null) =>
  key?.startsWith("tms_") ? "TMS write not confirmed" : label(ESCALATIONS, key);
export const eventName = (type: string) => label(EVENTS, type);

export function eventDetail(type: string, detail: Record<string, unknown>): string {
  const text = (key: string) => (typeof detail[key] === "string" ? (detail[key] as string) : "");
  switch (type) {
    case "ndr_received":
      return text("remark");
    case "intent_detected":
      return [
        spaced(text("intent")),
        label(LANGUAGES, text("language")),
        text("source") === "llm"
          ? "read by the AI model"
          : detail.fallback
            ? "read by rules, no AI model answered"
            : "read by rules",
      ].join(", ");
    case "validation":
      return `${label(ACTIONS, text("action"))}: ${detail.ok ? "allowed" : "not allowed"}`;
    case "operator_note":
      return `${text("actor")}: ${text("text")}`;
    case "takeover_started":
      return [text("actor"), text("reason")].filter(Boolean).join(": ");
    case "outreach_skipped":
      return "This customer said STOP on another parcel";
    case "escalated":
      return escalation(text("reason"));
    case "customer_replied":
      return text("channel") === "voice" ? "On the call" : "";
    case "case_closed":
      return label(ACTIONS, text("resolution"));
    case "takeover_ended":
    case "manual_message":
    case "call_started":
      return text("actor");
    default: {
      const tries = typeof detail.attempts === "number" && detail.attempts > 1;
      const note = [text("note"), tries ? `after ${detail.attempts} tries` : ""];
      const rest = note.filter(Boolean).join(", ");
      return [label(ACTIONS, text("action")), rest].filter(Boolean).join(": ");
    }
  }
}

const IN = "en-IN";
const TZ = "Asia/Kolkata";
export const number = (value: number) => value.toLocaleString(IN);
export const rupees = (value: number, digits = 2) =>
  `₹${value.toLocaleString(IN, { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
export const percent = (value: number | null) => (value === null ? "No data yet" : `${value}%`);

export function minutes(value: number | null): string {
  if (value === null) return "No data yet";
  if (value < 1) return "Under 1 min";
  if (value < 120) return `${Math.round(value)} min`;
  if (value < 2880) return `${(value / 60).toFixed(1)} hours`;
  return `${(value / 1440).toFixed(1)} days`;
}

export function when(iso: string | null): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString(IN, {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    timeZone: TZ,
  });
}
export const clock = (iso: string) =>
  new Date(iso).toLocaleTimeString(IN, { hour: "numeric", minute: "2-digit", timeZone: TZ });
export const plainDate = (day: string, locale = IN) =>
  new Date(`${day}T00:00:00+05:30`).toLocaleDateString(locale, {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: TZ,
  });

export const olderThan = (iso: string | null, minutes: number) =>
  !iso || Date.now() - new Date(iso).getTime() > minutes * 60_000;

/** How long something has been going on: "12 min", "3 h". */
export const lasting = (iso: string) =>
  ago(iso).replace(" ago", "").replace("just now", "under 1 min");

/** Today in India, as the date fields expect it, moved by some days. */
export const indiaDay = (offset = 0) =>
  new Date(Date.now() + offset * 86_400_000).toLocaleDateString("en-CA", { timeZone: TZ });

export function ago(iso: string | null): string {
  if (!iso) return "never";
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} h ago`;
  return `${Math.floor(seconds / 86400)} d ago`;
}
