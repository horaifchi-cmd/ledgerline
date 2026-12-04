"use client";

import { useEffect, useState, type ReactNode } from "react";

import { CookieBanner } from "@/components/cookie-banner";
import { COPY } from "@/lib/copy";
import { CONSENT_EVENT, consentCookie, optionalAllowed, readConsent } from "@/lib/consent.mjs";

function choose(choice: "all" | "essential" | null) {
  document.cookie = consentCookie(choice, window.location.protocol === "https:");
  window.dispatchEvent(new Event(CONSENT_EVENT));
}

function useCookies(): string | null {
  const [cookies, setCookies] = useState<string | null>(null);
  useEffect(() => {
    const read = () => setCookies(document.cookie);
    read();
    window.addEventListener(CONSENT_EVENT, read);
    return () => window.removeEventListener(CONSENT_EVENT, read);
  }, []);
  return cookies;
}

export function CookieConsent() {
  const cookies = useCookies();
  // Nothing on the server render: the choice is only known in the browser.
  if (cookies === null || readConsent(cookies)) return null;
  return <CookieBanner onChoose={choose} />;
}

export function CookieSettingsButton() {
  return <button type="button" className="link-button" onClick={() => choose(null)}>{COPY.consent.settings}</button>;
}

/** Wrap any analytics or marketing script in this. It renders nothing without consent. */
export function OptionalScripts({ children }: { children: ReactNode }) {
  const cookies = useCookies();
  return cookies !== null && optionalAllowed(cookies) ? <>{children}</> : null;
}
