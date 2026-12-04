import { NextResponse } from "next/server";

import { ApiError, searchInstruments } from "@/lib/api";
import { getSession } from "@/lib/session";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const session = await getSession();
  if (!session) {
    return NextResponse.json(
      { detail: { code: "unauthorized", message: "Sign in to search." } },
      { status: 401 },
    );
  }

  const url = new URL(request.url);
  const q = (url.searchParams.get("q") ?? "").slice(0, 80);
  const type = url.searchParams.get("type");
  const limitRaw = Number(url.searchParams.get("limit") ?? "50");
  const limit = Number.isFinite(limitRaw) ? Math.min(100, Math.max(1, Math.trunc(limitRaw))) : 50;
  if (type !== null && type !== "all" && type !== "stock" && type !== "etf") {
    return NextResponse.json(
      { detail: { code: "invalid_type", message: "Unknown instrument filter." } },
      { status: 422 },
    );
  }

  try {
    const payload = await searchInstruments(q, type ?? "all", limit);
    return NextResponse.json(payload, { headers: { "cache-control": "no-store" } });
  } catch (error) {
    if (error instanceof ApiError) {
      return NextResponse.json(
        { detail: { code: error.code, message: error.message } },
        { status: error.status },
      );
    }
    return NextResponse.json(
      { detail: { code: "api_unavailable", message: "The workspace API is unavailable." } },
      { status: 503 },
    );
  }
}
