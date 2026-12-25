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
  timeline: { id: string; type: string; detail: Record<string, unknown>; at: string }[];
};

export type CasePage = { data: CaseRow[]; page: number; per_page: number; total: number };

export type Group = { key: string; cases: number; rescued: number; rto: number };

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
    total_inr: number;
    per_rescue_inr: number | null;
    llm_calls: number;
    prompt_tokens: number;
    output_tokens: number;
    outbound_messages: number;
    message_cost_inr: number;
  };
  writes: Record<string, number>;
  by_reason: Group[];
  by_brand: Group[];
  by_resolution: Record<string, number>;
  by_language: Record<string, number>;
  targets: Record<string, number>;
};

export type WorkerStatus = {
  ingestion: { status: string; last_completed_at: string | null; updated_at: string | null };
  jobs: Record<string, Record<string, number>>;
};

export type CustomerChat = {
  brand: string;
  language: string;
  closed: boolean;
  with_person: boolean;
  read_only: boolean;
  messages: ChatMessage[];
  call?: { id: string; status: "ringing" | "answered" } | null;
  must_type?: boolean;
  /** Only after a voice turn: the text to read aloud, without links or addresses. */
  speak?: string;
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
