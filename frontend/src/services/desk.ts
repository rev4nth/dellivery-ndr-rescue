import { apiGet, apiPost } from "@/services/api-client";
import type {
  Activity,
  BrandSettings,
  CaseDetail,
  CasePage,
  CustomerChat,
  Metrics,
  WorkerStatus,
} from "@/types/desk";

export type Source = "pilot" | "eval";
export type CaseFilters = Partial<
  Record<
    | "source"
    | "status"
    | "reason"
    | "language"
    | "brand"
    | "escalated"
    | "replied"
    | "date_from"
    | "date_to"
    | "q"
    | "page"
    | "per_page",
    string
  >
>;

export function caseQuery(filters: CaseFilters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) if (value) params.set(key, value);
  return params.toString();
}

export const fetchCases = (filters: CaseFilters) =>
  apiGet<CasePage>(`/api/v1/cases?${caseQuery(filters)}`);
export const fetchCase = (id: string) => apiGet<CaseDetail>(`/api/v1/cases/${id}`);
export const fetchMetrics = (source: Source, from = "", to = "") => {
  const params = new URLSearchParams({ source });
  if (from) params.set("date_from", from);
  if (to) params.set("date_to", to);
  return apiGet<Metrics>(`/api/v1/metrics?${params}`);
};
export const fetchActivity = () => apiGet<Activity[]>("/api/v1/activity?limit=10");
export const checkToken = (token: string) => apiGet<WorkerStatus>("/api/v1/worker", token);
export const fetchWorker = () => apiGet<WorkerStatus>("/api/v1/worker");

const conversation = (id: string) => `/api/v1/conversations/${id}`;
export const takeOver = (id: string, actor: string, reason: string) =>
  apiPost<void>(`${conversation(id)}/takeover`, { actor, reason: reason || null });
export const addNote = (id: string, actor: string, text: string) =>
  apiPost<void>(`${conversation(id)}/notes`, { actor, text });
export const release = (id: string, actor: string) =>
  apiPost<void>(`${conversation(id)}/release`, { actor });
export const sendManual = (id: string, actor: string, text: string) =>
  apiPost<void>(`${conversation(id)}/messages`, { actor, text });

export const callCustomer = (id: string, actor: string) =>
  apiPost<void>(`${conversation(id)}/call`, { actor });

export const fetchBrands = () => apiGet<BrandSettings[]>("/api/v1/brands");
export const saveBrand = (
  change: Pick<BrandSettings, "brand" | "tone" | "actions" | "languages" | "voice_call">,
  actor: string,
) => apiPost<void>("/api/v1/brands", { ...change, actor });

export const fetchChat = (id: string) => apiGet<CustomerChat>(`/api/chat/${id}`);
export const sendChat = (id: string, text: string, voice = false) =>
  apiPost<CustomerChat>(`/api/chat/${id}/messages`, { text, voice });
export const answerCall = (id: string, language: string) =>
  apiPost<CustomerChat>(`/api/chat/${id}/call/answer`, { language });
export const endCall = (id: string) => apiPost<void>(`/api/chat/${id}/call/end`, {});
