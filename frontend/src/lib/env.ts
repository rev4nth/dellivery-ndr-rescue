const DEFAULT_API_URL = "http://localhost:8000";

export function getApiBaseUrl(): string {
  const value = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (!value) {
    return DEFAULT_API_URL;
  }
  // Behind the reverse proxy the API shares the console's origin, so no address is built in.
  if (value === "/") {
    return "";
  }

  try {
    return new URL(value).toString().replace(/\/$/, "");
  } catch {
    throw new Error("NEXT_PUBLIC_API_URL must be a valid URL");
  }
}
