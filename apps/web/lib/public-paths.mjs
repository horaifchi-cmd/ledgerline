const PUBLIC = new Set(["/sign-in", "/sign-up", "/terms", "/privacy", "/risk-disclaimer"]);

/** Pages and routes a signed-out visitor may reach. Everything else is protected. */
export function isPublicPath(pathname) {
  return PUBLIC.has(pathname) || pathname.startsWith("/v1/auth/") || pathname === "/tools/risk-calculator" || pathname.startsWith("/tools/risk-calculator/");
}
