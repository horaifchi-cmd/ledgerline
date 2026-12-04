import { apiTimeout } from "./api-timeout.mjs";

export type AuthConfig = { google: boolean; demo: boolean; emailDelivery: "console" | "email" };

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";
const CLOSED: AuthConfig = { google: false, demo: false, emailDelivery: "email" };

/** What the API allows on the sign-in page. If it can't be asked, offer email only. */
export async function getAuthConfig(): Promise<AuthConfig> {
  try {
    const response = await fetch(`${API_URL}/v1/auth/config`, { cache: "no-store", signal: AbortSignal.timeout(apiTimeout(4_000)) });
    return response.ok ? ((await response.json()) as AuthConfig) : CLOSED;
  } catch {
    return CLOSED;
  }
}
