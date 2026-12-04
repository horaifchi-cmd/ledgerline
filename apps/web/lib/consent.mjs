export const CONSENT_COOKIE = "ll_consent";
export const CONSENT_MAX_AGE_SECONDS = 60 * 60 * 24 * 182;
export const CONSENT_EVENT = "ledgerline:consent";

/** "all", "essential", or null when the visitor has not chosen. */
export function readConsent(cookieString) {
  const match = String(cookieString ?? "").match(/(?:^|;\s*)ll_consent=(all|essential)(?:;|$)/);
  return match ? match[1] : null;
}

export function consentCookie(choice, secure) {
  const maxAge = choice ? CONSENT_MAX_AGE_SECONDS : 0;
  return `${CONSENT_COOKIE}=${choice ?? ""}; Path=/; Max-Age=${maxAge}; SameSite=Lax${secure ? "; Secure" : ""}`;
}

/** Optional scripts may load only after an explicit "all". Silence is a no. */
export function optionalAllowed(cookieString) {
  return readConsent(cookieString) === "all";
}
