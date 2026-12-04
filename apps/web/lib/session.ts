import { cookies } from "next/headers";
import {
  createSessionToken as createToken,
  readSessionToken as readToken,
  SESSION_COOKIE,
  SESSION_MAX_AGE_SECONDS,
} from "./session-token.mjs";

export { SESSION_COOKIE, SESSION_MAX_AGE_SECONDS };

export type Session = {
  userId: string;
  email: string;
  plan: "free" | "pro" | "elite";
  issuedAt: number;
};

export function createSessionToken(session: Session): string {
  return createToken(session);
}

export function readSessionToken(token: string | undefined): Session | null {
  return readToken(token) as Session | null;
}

export async function getSession(): Promise<Session | null> {
  const store = await cookies();
  return readSessionToken(store.get(SESSION_COOKIE)?.value);
}
