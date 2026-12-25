import { apiGet } from "@/services/api-client";
import type { HealthResponse } from "@/types/health";

export function fetchHealth(): Promise<HealthResponse> {
  return apiGet<HealthResponse>("/health");
}
