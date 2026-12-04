import { createHmac } from "node:crypto";

/**
 * Headers that tell the API which visitor a forwarded request came from. The
 * proof stops anyone calling the API directly from inventing addresses. The
 * address itself is only as good as the X-Forwarded-For set by the host in
 * front of this server.
 */
export function clientIpHeaders(forwardedFor, secret = process.env.SESSION_SECRET) {
  const ip = (forwardedFor ?? "").split(",").pop()?.trim() ?? "";
  if (!ip || ip.length > 64 || !secret) return {};
  return {
    "x-ledgerline-client-ip": ip,
    "x-ledgerline-client-proof": createHmac("sha256", secret).update(`client-ip:${ip}`).digest("hex"),
  };
}
