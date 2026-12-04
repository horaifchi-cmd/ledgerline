import { CookieSettingsButton } from "@/components/cookie-consent";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <span>Research tool · not investment advice</span>
      <nav aria-label="Legal">
        <a href="/privacy">Privacy</a>
        <a href="/terms">Terms</a>
        <a href="/risk-disclaimer">Risk Disclaimer</a>
        <a href="/tools/risk-calculator">Risk calculator</a>
        <CookieSettingsButton />
      </nav>
    </footer>
  );
}
