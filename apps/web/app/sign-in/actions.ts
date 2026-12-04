"use server";

import { headers } from "next/headers";

import { clientIpHeaders } from "@/lib/client-ip.mjs";
import { safeNext } from "@/lib/safe-next.mjs";
import { LINK_MINUTES } from "@/lib/sign-in-copy.mjs";
import type { SignInState } from "@/components/sign-in-view";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

export async function requestSignInLink(_previous: SignInState, formData: FormData): Promise<SignInState> {
  const email = String(formData.get("email") ?? "").trim();
  if (!email || email.length > 254) return { status: "error", code: "invalid_email", email };
  const incoming = await headers();
  try {
    const response = await fetch(`${API_URL}/v1/auth/magic-link`, {
      method: "POST",
      headers: { "content-type": "application/json", ...clientIpHeaders(incoming.get("x-forwarded-for")) },
      body: JSON.stringify({ email, next: safeNext(String(formData.get("next") ?? "")) }),
      cache: "no-store",
      signal: AbortSignal.timeout(20_000),
    });
    if (response.ok) {
      const body = (await response.json()) as { expiresInMinutes?: number };
      return { status: "sent", email, minutes: body.expiresInMinutes ?? LINK_MINUTES };
    }
    if (response.status === 429) return { status: "error", code: "rate_limited", email };
    if (response.status === 422) return { status: "error", code: "invalid_email", email };
    return { status: "error", code: "email_failed", email };
  } catch {
    return { status: "error", code: "unavailable", email };
  }
}
