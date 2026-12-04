import { COPY } from "../lib/copy";

/** Presentation only. The two choices carry equal weight. */
export function CookieBanner({ onChoose }: { onChoose?: (choice: "all" | "essential") => void }) {
  return (
    <section className="consent" aria-label={COPY.consent.title}>
      <p>
        <b>{COPY.consent.title}.</b> {COPY.consent.body} <a href="/privacy">{COPY.consent.more}</a>
      </p>
      <div className="consent-actions">
        <button type="button" className="btn" onClick={() => onChoose?.("essential")}>{COPY.consent.essential}</button>
        <button type="button" className="btn" onClick={() => onChoose?.("all")}>{COPY.consent.all}</button>
      </div>
    </section>
  );
}
