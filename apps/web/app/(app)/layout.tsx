import { redirect } from "next/navigation";

import { ApiError, getInstruments, getMe, getMeta, getUsage, getWatchlist } from "@/lib/api";
import { getSession } from "@/lib/session";
import { Rail, MobileTabs } from "@/components/rail";
import { TopBar } from "@/components/topbar";
import { SampleBanner } from "@/components/ui";
import { SiteFooter } from "@/components/site-footer";
import { ServiceUnavailable } from "@/components/service-unavailable";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const session = await getSession();
  if (!session) redirect("/sign-in");

  // One round of parallel reads; the account row must exist before the shell can
  // show a plan or a credit balance. Fixture numbers never stand in for these.
  const [me, usage, watchlist, instruments, meta] = await Promise.all([
    getMe(),
    getUsage(),
    getWatchlist(),
    getInstruments(),
    getMeta(),
  ]).catch((error: unknown) => {
    if (error instanceof ApiError && error.status === 503) {
      return [null, null, null, null, null] as const;
    }
    if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
      redirect("/sign-in");
    }
    throw error;
  });

  return (
    <div className="shell">
      <a className="skip-link" href="#main">Skip to content</a>
      <Rail
        session={session}
        me={me}
        watchCount={watchlist ? watchlist.items.length : null}
        usage={usage}
      />
      <div className="main">
        <TopBar instruments={instruments ?? []} />
        <main className="content" id="main" tabIndex={-1}>
          {meta ? <SampleBanner asOf={meta.asOf} /> : null}
          {me ? children : <ServiceUnavailable detail="GET /v1/me failed" />}
          <SiteFooter />
        </main>
      </div>
      <MobileTabs />
    </div>
  );
}
