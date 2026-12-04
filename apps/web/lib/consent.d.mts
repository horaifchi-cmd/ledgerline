export const CONSENT_COOKIE: string;
export const CONSENT_MAX_AGE_SECONDS: number;
export const CONSENT_EVENT: string;
export function readConsent(cookieString: string): "all" | "essential" | null;
export function consentCookie(choice: "all" | "essential" | null, secure: boolean): string;
export function optionalAllowed(cookieString: string): boolean;
