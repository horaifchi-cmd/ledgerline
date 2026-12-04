import { redirect } from "next/navigation";

import { getMe } from "@/lib/api";
import { getAuthConfig } from "@/lib/auth-config";
import { safeNext } from "@/lib/safe-next.mjs";
import { SignInForm } from "@/components/sign-in-form";
import { BrandMark } from "@/components/icons";

export const metadata = { title: "Sign in" };

export default async function SignInPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string | string[]; error?: string | string[] }>;
}) {
  const params = await searchParams;
  const nextPath = safeNext(params.next);
  // A cookie can be signed but no longer map to an account. Verify against the
  // database before bouncing a visitor onward, or a stale cookie becomes a loop.
  const existing = await getMe().catch(() => null);
  if (existing) redirect(nextPath);
  const config = await getAuthConfig();
  const urlError = typeof params.error === "string" ? params.error : null;

  return (
    <div className="auth">
      <section className="auth-art" aria-labelledby="auth-statement">
        <span className="auth-brand">
          <BrandMark size={28} />
          <span className="brand-word">Ledger<i>line</i></span>
        </span>
        <h1 id="auth-statement">
          Research that <em>shows its evidence.</em>
        </h1>
        <p>Sign in or create a free account. 5 evidence-based reports a month, no card needed.</p>
        <div className="auth-foot">US-listed stocks and ETFs</div>
      </section>

      <main className="auth-panel" aria-labelledby="auth-heading">
        <SignInForm
          nextPath={nextPath}
          urlError={urlError}
          demo={config.demo}
          google={config.google}
          localDelivery={config.emailDelivery === "console"}
        />
      </main>
    </div>
  );
}
