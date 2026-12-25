import { getApiBaseUrl } from "@/lib/env";
import { getOpsToken, signOut } from "@/lib/session";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init: RequestInit, token?: string): Promise<T> {
  const used = token ?? getOpsToken();
  const desk = path.startsWith("/api/v1");
  let response: Response;
  try {
    response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      cache: "no-store",
      headers: {
        Accept: "application/json",
        ...(init.body ? { "Content-Type": "application/json" } : {}),
        ...(used && desk ? { "X-Ops-Token": used } : {}),
      },
    });
  } catch {
    throw new ApiError("The API is not reachable. Check your connection and try again.", 0);
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      error?: { message?: string };
    } | null;
    // While signing in, the form itself explains a wrong token.
    if (response.status === 401 && desk && token === undefined) signOut(true);
    throw new ApiError(
      body?.error?.message ??
        (response.status === 429
          ? "Too many requests. Wait a moment and try again."
          : `The request failed (${response.status}).`),
      response.status,
    );
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function apiGet<T>(path: string, token?: string): Promise<T> {
  return request<T>(path, { method: "GET" }, token);
}

export function apiPost<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, { method: "POST", body: JSON.stringify(body) });
}
