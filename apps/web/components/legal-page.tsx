import Link from "next/link";

import { SiteFooter } from "@/components/site-footer";
import { BrandMark } from "@/components/icons";
import { LEGAL_UPDATED, type LegalDoc } from "@/lib/legal";

export function LegalPage({ doc }: { doc: LegalDoc }) {
  return (
    <div className="legal">
      <Link href="/sign-in" className="auth-brand" aria-label="Ledgerline">
        <BrandMark size={24} />
        <span className="brand-word">Ledger<i>line</i></span>
      </Link>
      <main>
        <h1>{doc.title}</h1>
        <p className="legal-date">Last updated {LEGAL_UPDATED}</p>
        <p>{doc.intro}</p>
        {doc.sections.map((section) => (
          <section key={section.heading}>
            <h2>{section.heading}</h2>
            {section.body?.map((text) => <p key={text}>{text}</p>)}
            {section.points ? <ul>{section.points.map((text) => <li key={text}>{text}</li>)}</ul> : null}
          </section>
        ))}
        {doc.contact ? <p className="legal-contact">Contact: <a href={`mailto:${doc.contact}`}>{doc.contact}</a></p> : null}
      </main>
      <SiteFooter />
    </div>
  );
}
