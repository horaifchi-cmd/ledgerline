export const LINK_MINUTES = 15;

export const ERRORS = {
  link_invalid: "That sign-in link has expired or was already used. Request a new one below.",
  rate_limited: "That's a few links already. Please try again in an hour.",
  google_cancelled: "Google sign-in was cancelled. You can try again or use an email link.",
  google_failed: "We couldn't finish signing you in with Google. Please try again.",
  google_unavailable: "Google sign-in isn't available right now. Use an email link instead.",
  email_failed: "We couldn't send the email just now. Please try again.",
  invalid_email: "Enter a valid email address.",
  code_invalid: "That code isn't right or has expired. Check the latest email, or ask for a new one.",
  demo_failed: "The demo couldn't open. Please try again.",
  unavailable: "Sign-in is unavailable for a moment. Please try again.",
};

export function errorMessage(code) {
  if (!code) return null;
  return Object.hasOwn(ERRORS, code) ? ERRORS[code] : ERRORS.unavailable;
}
