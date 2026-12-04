import Link from "next/link";
import { redirect } from "next/navigation";
import { getMe } from "@/lib/api";
import { SignInForm } from "@/components/sign-in-form";
import { BrandMark } from "@/components/icons";

export const metadata = { title: "Sign in" };

function safeNext(value: string | string[] | undefined): string {
  const raw = Array.isArray(value) ? value[0] : value;
  if (!raw || !raw.startsWith("/") || raw.startsWith("//")) return "/";
  return raw;
}

export default async function SignInPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string | string[] }>;
}) {
  // A cookie can be signed but no longer map to an account. Verify against the
  // database before bouncing a visitor onward, or a stale cookie becomes a loop.
  const existing = await getMe().catch(() => null);
  if (existing) redirect("/");
  const params = await searchParams;
  const nextPath = safeNext(params.next);

  return (
    <div className="auth">
      <section className="auth-art" aria-labelledby="auth-statement">
        <Link href="/sign-in" className="auth-brand" aria-label="Ledgerline">
          <BrandMark size={28} />
          <span className="brand-word">Ledger<i>line</i></span>
        </Link>

        <h1 id="auth-statement">
          Read the tape. <em>Keep the evidence.</em>
        </h1>
        <p>
          A research workspace for US-listed equities. Deterministic levels come first; a
          narrative is allowed only where a citation can be shown. There is no order path, by
          design.
        </p>
        <div className="auth-foot">
          <span>Evidence-bound workspace · M5</span>
          <span>·</span>
          <span>Research, not advice</span>
        </div>
      </section>

      <section className="auth-panel" aria-labelledby="auth-heading">
        <Link href="/sign-in" className="auth-brand auth-brand-mobile" aria-label="Ledgerline">
          <BrandMark size={24} />
          <span className="brand-word">Ledger<i>line</i></span>
        </Link>
        <div className="auth-card">
          <div className="kicker">Workspace access</div>
          <h2 id="auth-heading">Sign in to Ledgerline.</h2>
          <p>
            This build has no real accounts. The button below creates a local demo session so the
            interface, route protection, and layout can be reviewed.
          </p>

          <div className="demo-row">
            <span className="avatar" aria-hidden="true">AM</span>
            <span className="demo-meta">
              <b>Demo analyst</b>
              <span>Pro plan · 60 credits · read-only</span>
            </span>
          </div>

          <SignInForm nextPath={nextPath} />

          <div className="auth-hr">No password in this build</div>
          <p className="auth-note">
            Identity is an open decision (D3). Until it is made, the session is a signed,
            HttpOnly cookie with a seven-day lifetime. No email, password, or market data leaves
            this machine.
          </p>
          <p className="auth-note">
            By continuing you acknowledge the fixture build is for interface review, not
            investment research. Nothing here is investment advice.
          </p>
        </div>
      </section>
    </div>
  );
}