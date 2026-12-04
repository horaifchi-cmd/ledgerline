import { NextResponse, type NextRequest } from "next/server";
import { cookies } from "next/headers";
import {
  createSessionToken,
  getSession,
  SESSION_COOKIE,
  SESSION_MAX_AGE_SECONDS,
  type Session,
} from "@/lib/session";

export const dynamic = "force-dynamic";

const DEMO_SESSION: Session = {
  userId: "00000000-0000-4000-8000-000000000001",
  email: "demo@ledgerline.local",
  plan: "pro",
  issuedAt: 0,
};

function forbidden(request: NextRequest) {
  const origin = request.headers.get("origin");
  const host = request.headers.get("host");
  if (!origin) return null;
  try {
    if (new URL(origin).host !== host) {
      return NextResponse.json({ error: "origin_mismatch" }, { status: 403 });
    }
  } catch {
    return NextResponse.json({ error: "origin_mismatch" }, { status: 403 });
  }
  return null;
}

export async function GET() {
  const session = await getSession();
  if (!session) return NextResponse.json({ session: null }, { status: 401 });
  return NextResponse.json({ session: { email: session.email, plan: session.plan } });
}

export async function POST(request: NextRequest) {
  const denied = forbidden(request);
  if (denied) return denied;

  const session: Session = { ...DEMO_SESSION, issuedAt: Math.floor(Date.now() / 1000) };
  const token = createSessionToken(session);
  const response = NextResponse.json({ ok: true, session: { email: session.email, plan: session.plan } });
  response.cookies.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    secure: request.nextUrl.protocol === "https:",
    path: "/",
    maxAge: SESSION_MAX_AGE_SECONDS,
  });
  return response;
}

export async function DELETE() {
  const store = await cookies();
  store.set(SESSION_COOKIE, "", {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 0,
  });
  return NextResponse.json({ ok: true });
}