"use server";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { apiTimeout } from "@/lib/api-timeout.mjs";
import { clientIpHeaders } from "@/lib/client-ip.mjs";
import { safeNext } from "@/lib/safe-next.mjs";
import { CODE_MINUTES } from "@/lib/sign-in-copy.mjs";
import { SESSION_COOKIE, SESSION_MAX_AGE_SECONDS } from "@/lib/session";
import type { CodeState, SignInState } from "@/components/sign-in-view";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

export async function requestSignInCode(_previous: SignInState, formData: FormData): Promise<SignInState> {
  const email = String(formData.get("email") ?? "").trim();
  if (!email || email.length > 254) return { status: "error", code: "invalid_email", email };
  const incoming = await headers();
  try {
    const response = await fetch(`${API_URL}/v1/auth/code/request`, {
      method: "POST",
      headers: { "content-type": "application/json", ...clientIpHeaders(incoming.get("x-forwarded-for")) },
      body: JSON.stringify({ email }),
      cache: "no-store",
      signal: AbortSignal.timeout(apiTimeout(20_000)),
    });
    if (response.ok) {
      const body = (await response.json()) as { expiresInMinutes?: number };
      return { status: "sent", email, minutes: body.expiresInMinutes ?? CODE_MINUTES };
    }
    if (response.status === 429) return { status: "error", code: "rate_limited", email };
    if (response.status === 422) return { status: "error", code: "invalid_email", email };
    return { status: "error", code: "email_failed", email };
  } catch {
    return { status: "error", code: "unavailable", email };
  }
}

export async function verifySignInCode(_previous: CodeState, formData: FormData): Promise<CodeState> {
  const email = String(formData.get("email") ?? "").trim();
  const code = String(formData.get("code") ?? "").replace(/\s+/g, "");
  if (!/^\d{6}$/.test(code)) return { error: "code_invalid" };

  let token: string | undefined;
  let target = "/";
  try {
    const response = await fetch(`${API_URL}/v1/auth/code`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ email, code, next: safeNext(String(formData.get("next") ?? "")) }),
      cache: "no-store",
      signal: AbortSignal.timeout(apiTimeout(20_000)),
    });
    if (response.status === 400) return { error: "code_invalid" };
    if (!response.ok) return { error: "unavailable" };
    target = safeNext(((await response.json()) as { next?: string }).next);
    token = response.headers
      .getSetCookie()
      .find((value) => value.startsWith(`${SESSION_COOKIE}=`))
      ?.split(";")[0]
      .slice(SESSION_COOKIE.length + 1);
  } catch {
    return { error: "unavailable" };
  }
  if (!token) return { error: "unavailable" };

  const incoming = await headers();
  (await cookies()).set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    secure: incoming.get("origin")?.startsWith("https://") ?? false,
    path: "/",
    maxAge: SESSION_MAX_AGE_SECONDS,
  });
  redirect(target);
}
