export const CODE_MINUTES = 15;

export const ERRORS = {
  code_invalid: "That code isn't right or has expired. Check the latest email, or ask for a new one.",
  rate_limited: "That's a few codes already. Please try again in an hour.",
  google_cancelled: "Google sign-in was cancelled. You can try again or use your email.",
  google_failed: "We couldn't finish signing you in with Google. Please try again.",
  google_unavailable: "Google sign-in isn't set up yet. Use your email instead.",
  email_failed: "We couldn't send the email just now. Please try again.",
  invalid_email: "Enter a valid email address.",
  account_deleted: "Your account and its data have been deleted.",
  demo_failed: "The demo couldn't open. Please try again.",
  unavailable: "Sign-in is unavailable for a moment. Please try again.",
};

/** Codes that describe how the site is set up, not something that went wrong. */
export const NOTICES = new Set(["google_unavailable", "account_deleted"]);

export function errorMessage(code) {
  if (!code) return null;
  return Object.hasOwn(ERRORS, code) ? ERRORS[code] : ERRORS.unavailable;
}
