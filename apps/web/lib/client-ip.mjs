import { createHmac } from "node:crypto";

/**
 * Headers that tell the API which visitor a forwarded request came from. The
 * proof stops anyone calling the API directly from inventing addresses. The
 * address itself is only as good as the X-Forwarded-For set by the host in
 * front of this server.
 */
export function clientIpHeaders(forwardedFor, secret = process.env.SESSION_SECRET, hops = process.env.TRUSTED_PROXY_HOPS) {
  const entries = (forwardedFor ?? "").split(",").map((entry) => entry.trim()).filter(Boolean);
  // 1 is the last entry (added by the nearest proxy), 2 the one before it.
  const back = Math.max(1, Math.floor(Number(hops) || 1));
  const ip = entries[Math.max(0, entries.length - back)] ?? "";
  if (!ip || ip.length > 64 || !secret) return {};
  return {
    "x-ledgerline-client-ip": ip,
    "x-ledgerline-client-proof": createHmac("sha256", secret).update(`client-ip:${ip}`).digest("hex"),
  };
}
