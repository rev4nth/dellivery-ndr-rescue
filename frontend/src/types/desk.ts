export type ConversationSummary = {
  id: string;
  state: string;
  language: string;
  last_intent: string | null;
  human_takeover: boolean;
  last_message_at: string | null;
  last_customer_message_at: string | null;
};

export type CaseRow = {
  id: string;
  ndr_id: string;
  awb: string;
  brand: string;
  customer: string;
  phone: string;
  city: string;
  reason: string;
  courier_remark: string;
  attempt_no: number;
  status: string;
  resolution: string | null;
  escalation_reason: string | null;
  tms_status: string | null;
  payment_mode: string;
  cod_amount: number;
  opted_out: boolean;
  attempted_at: string;
  created_at: string;
  resolved_at: string | null;
  conversation: ConversationSummary | null;
};

export type ChatMessage = {
  id: string;
  sender: "agent" | "customer" | "human";
  text: string;
  at: string;
  voice?: boolean;
};

export type CaseDetail = CaseRow & {
  shipment: {
    items: { name: string; qty: number }[];
    address: { line1: string; landmark: string | null; city: string; pincode: string };
    next_attempt: { date: string; slot: string } | null;
    payment_link: string | null;
  };
  collected: {
    date: string | null;
    slot: string | null;
    address: Record<string, string>;
    awaiting: string | null;
    pending: string[];
    done: string[];
  };
  messages: ChatMessage[];
  actions: {
    id: string;
    type: string;
    status: string;
    idempotency_key: string;
    error: string | null;
    created_at: string;
  }[];
  timeline: TimelineEvent[];
  takeover: { actor: string; started_at: string; reason: string | null } | null;
};

export type TimelineEvent = {
  id: string;
  type: string;
  detail: Record<string, unknown>;
  at: string;
};

export type Activity = TimelineEvent & { case_id: string; awb: string; brand: string };

export type CasePage = { data: CaseRow[]; page: number; per_page: number; total: number };

export type Group = {
  key: string;
  cases: number;
  replied: number;
  rescued: number;
  rto: number;
};

export type TrendPoint = {
  at: string;
  contacted: number;
  rescued: number;
  closed: number;
  escalated: number;
};

export type Metrics = {
  totals: Record<
    | "cases"
    | "contacted"
    | "customer_replied"
    | "resolved"
    | "rescued"
    | "rto_confirmed"
    | "opted_out"
    | "escalated"
    | "pending_conversations"
    | "human_takeovers",
    number
  >;
  rates: Record<
    | "rescued_pct_of_replied"
    | "rescued_pct_of_contacted"
    | "replied_pct_of_contacted"
    | "tms_write_success_pct"
    | "rto_pct_of_cases"
    | "contacted_within_30_min_of_attempt_pct"
    | "contacted_within_30_min_of_ingest_pct",
    number | null
  >;
  timings_min: Record<
    "median_attempt_to_contact" | "median_ingest_to_contact" | "median_contact_to_resolution",
    number | null
  >;
  cost: {
    ai_inr: number;
    messaging_inr: number;
    infra_monthly_inr: number | null;
    total_inr: number;
    per_rescue_inr: number | null;
    llm_calls: number;
    prompt_tokens: number;
    output_tokens: number;
    outbound_messages: number;
    message_cost_inr: number;
  };
  ai: {
    messages_read: number;
    read_by_model: number;
    read_by_rules: number;
    fallback_to_rules: number;
    fallback_pct: number | null;
    calls_ok: number;
    calls_failed: number;
    median_latency_ms: number | null;
    errors: Record<string, number>;
  };
  writes: Record<string, number>;
  writes_by_action: Record<string, Record<string, number>>;
  trend: { unit: "hour" | "day"; points: TrendPoint[] };
  by_language_performance: Group[];
  by_reason: Group[];
  by_brand: Group[];
  by_resolution: Record<string, number>;
  by_language: Record<string, number>;
  targets: Record<string, number>;
};

export type WorkerStatus = {
  ingestion: { status: string; last_completed_at: string | null; updated_at: string | null };
  jobs: Record<string, Record<string, number>>;
  overdue_queues: number;
  model: {
    configured: boolean;
    recent_calls: number;
    recent_ok: number;
    last_ok_at: string | null;
    last_error: string | null;
  };
  /** Missing while an older backend is still running. */
  redis?: { configured: boolean; connected: boolean; latency_ms: number | null };
  providers?: AiProvider[];
};

export type AiProvider = {
  name: string;
  recent_calls: number;
  recent_ok: number;
  median_ms: number | null;
  models: {
    model: string;
    state: "ready" | "paused" | "testing";
    retry_in_seconds: number | null;
    reason: string | null;
  }[];
};

export type CustomerChat = {
  brand: string;
  item: string;
  amount: number;
  payment_mode: string;
  next_attempt: { date: string; slot: string } | null;
  returning: boolean;
  awaiting_yes: boolean;
  language: string;
  closed: boolean;
  with_person: boolean;
  read_only: boolean;
  messages: ChatMessage[];
  call?: {
    id: string;
    status: "ringing" | "answered";
    /** Said when the customer goes quiet, and before hanging up. */
    still_there?: string;
    goodbye?: string;
  } | null;
  must_type?: boolean;
  /** Only after a voice turn: the text to read aloud, without links or addresses. */
  speak?: string;
  /** The agent has said goodbye and the call is over. */
  end_call?: boolean;
};

export type BrandSettings = {
  brand: string;
  cases: number;
  tone: string;
  actions: string[];
  languages: string[];
  voice_call: boolean;
  changed_by: string | null;
  changed_at: string | null;
};
