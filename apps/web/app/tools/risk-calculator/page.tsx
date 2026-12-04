import type { Metadata } from "next";
import Link from "next/link";

import { BrandMark } from "@/components/icons";
import { RiskCalculator } from "@/components/risk-calculator";
import { SiteFooter } from "@/components/site-footer";
import { COPY } from "@/lib/copy";
import { normalizeTicker } from "@/lib/position-size.mjs";
import { getSession } from "@/lib/session";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.APP_URL ?? "http://127.0.0.1:3000"),
  title: COPY.calculator.title,
  description: COPY.calculator.description,
  alternates: { canonical: "/tools/risk-calculator" },
  openGraph: { title: COPY.calculator.title, description: COPY.calculator.description, url: "/tools/risk-calculator", type: "website" },
  robots: { index: true, follow: true },
};

export default async function RiskCalculatorPage({ searchParams }: { searchParams: Promise<{ ticker?: string | string[] }> }) {
  const params = await searchParams;
  const signedIn = Boolean(await getSession());

  return (
    <div className="calc-page">
      <header className="calc-header">
        <Link href={signedIn ? "/" : "/sign-in"} className="auth-brand" aria-label="Ledgerline">
          <BrandMark size={24} />
          <span className="brand-word">Ledger<i>line</i></span>
        </Link>
        <Link href={signedIn ? "/" : "/sign-in"} className="btn btn-sm">{signedIn ? "Open workspace" : "Sign in"}</Link>
      </header>
      <main>
        <h1 className="display">{COPY.calculator.heading}</h1>
        <p className="sub">{COPY.calculator.intro}</p>
        <p className="calc-disclaimer">{COPY.calculator.disclaimer} · <a href="/risk-disclaimer">Risk Disclaimer</a></p>
        <RiskCalculator signedIn={signedIn} initialTicker={normalizeTicker(typeof params.ticker === "string" ? params.ticker : "")} />
      </main>
      <SiteFooter />
    </div>
  );
}
