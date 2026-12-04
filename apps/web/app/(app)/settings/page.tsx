import { getMe, getMeta } from "@/lib/api";
import { getSession } from "@/lib/session";
import { withCurrent, formatZone } from "@/lib/timezones";
import { Badge, Eyebrow } from "@/components/ui";
import { ProfileForm } from "@/components/profile-form";
import { SignOutButton } from "@/components/sign-out-button";
import { IconLock } from "@/components/icons";

export const metadata = { title: "Settings" };

const PROVIDERS = { google: "Google", email: "Email code", demo: "Demo" } as const;

const dateFmt = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "long",
  day: "numeric",
  year: "numeric",
});

const timezones = withCurrent("America/New_York", Intl.supportedValuesOf("timeZone"));

export default async function SettingsPage() {
  const [session, me, meta] = await Promise.all([getSession(), getMe(), getMeta()]);
  const expiry = session ? new Date((session.issuedAt + 7 * 24 * 3600) * 1000) : null;
  const plan = me.entitlements.plan;
  const provider = me.user.provider ? PROVIDERS[me.user.provider] : "—";

  return (
    <>
      <div className="page-head">
        <div className="grow">
          <Eyebrow>Account · {plan} plan</Eyebrow>
          <h1 className="display">
            Settings, <em>without surprises.</em>
          </h1>
          <p className="sub">
            Timezone, timeframe, depth, and risk limits are saved to your account and applied
            to new analyses. No preference can place an order.
          </p>
        </div>
      </div>

      <div className="settings-grid section">
        <section className="panel surface-light" aria-labelledby="profile-heading">
          <div className="panel-head">
            <div>
              <h2 id="profile-heading">Profile</h2>
              <p className="lede">Signed in as {me.user.email}. No password is stored.</p>
            </div>
            <Badge tone="accent">{plan}</Badge>
          </div>
          <dl className="panel-rows">
            <div><dt>Name</dt><dd>{me.user.name ?? "—"}</dd></div>
            <div><dt>Email</dt><dd>{me.user.email}</dd></div>
            <div><dt>Signed in with</dt><dd>{provider}</dd></div>
            <div><dt>Plan</dt><dd>{plan} · {me.entitlements.creditsPerPeriod} credits / month</dd></div>
            <div><dt>User id</dt><dd className="mono">{me.user.id}</dd></div>
            <div><dt>Timezone</dt><dd>{formatZone(me.profile.timezone)}</dd></div>
          </dl>
        </section>

        <section className="panel surface-light" aria-labelledby="entitlements-heading">
          <div className="panel-head">
            <div>
              <h2 id="entitlements-heading">Entitlements</h2>
              <p className="lede">What the account may use right now.</p>
            </div>
            <Badge>Server-resolved</Badge>
          </div>
          <dl className="panel-rows">
            <div><dt>Timeframes</dt><dd>{me.entitlements.timeframes.join(" · ")}</dd></div>
            <div><dt>Depths</dt><dd>{me.entitlements.depths.join(" · ")}</dd></div>
            <div><dt>Watchlist</dt><dd>{me.entitlements.maxWatchlist} names</dd></div>
            <div><dt>History</dt><dd>{me.entitlements.historyMonths} months</dd></div>
            <div><dt>Export</dt><dd>{me.entitlements.export ? "Included" : "Not included"}</dd></div>
          </dl>
          <p className="panel-note">
            <IconLock size={12} /> The plan in the cookie is advisory. The database is the
            authority for plan, limits, and advanced depth.
          </p>
        </section>
      </div>

      <section className="panel surface-light section" aria-labelledby="prefs-heading">
        <div className="panel-head">
          <div>
            <h2 id="prefs-heading">Preferences</h2>
            <p className="lede">Saved to PostgreSQL. Validation runs on both sides; the API is the gate.</p>
          </div>
          <Badge tone="up" dot>Persisted</Badge>
        </div>
        <ProfileForm
          profile={me.profile}
          timezones={timezones}
          advancedDepth={me.entitlements.advancedDepth}
        />
      </section>

      <div className="settings-grid section">
        <section className="panel surface-light" aria-labelledby="data-heading">
          <div className="panel-head">
            <div>
              <h2 id="data-heading">Data & licensing</h2>
              <p className="lede">The boundary this product cannot cross without a contract.</p>
            </div>
            <Badge tone="warn">Open</Badge>
          </div>
          <dl className="panel-rows">
            <div><dt>Market data</dt><dd>{meta.provider.configured ? meta.provider.name : "None connected"}</dd></div>
            <div><dt>Quotes</dt><dd>{meta.provider.quotes ? "Delayed sample" : "Unavailable"}</dd></div>
            <div><dt>Fixture snapshot</dt><dd>{dateFmt.format(new Date(meta.asOf))}</dd></div>
            <div><dt>Coverage</dt><dd>US-listed stocks and ETFs</dd></div>
            <div><dt>Redistribution</dt><dd>No display rights secured</dd></div>
          </dl>
          <p className="panel-note">
            <IconLock size={12} /> {meta.provider.note}
          </p>
        </section>

        <section className="panel surface-light" aria-labelledby="security-heading">
          <div className="panel-head">
            <div>
              <h2 id="security-heading">Session & security</h2>
              <p className="lede">This browser’s sign-in.</p>
            </div>
            <Badge tone="up" dot>Signed</Badge>
          </div>
          <dl className="panel-rows">
            <div><dt>Expires</dt><dd>{expiry ? dateFmt.format(expiry) : "—"}</dd></div>
            <div><dt>Provider</dt><dd>{provider}</dd></div>
          </dl>
          <div className="panel-actions">
            <SignOutButton className="btn btn-sm" />
          </div>
        </section>
      </div>

      <section className="panel panel-danger section" aria-labelledby="danger-heading">
        <div className="panel-head">
          <div>
            <h2 id="danger-heading">Delete account</h2>
            <p className="lede">
              Not available in the demo. Deletion will cancel the subscription first, then remove
              data on a published schedule with a receipt.
            </p>
          </div>
          <button type="button" className="btn btn-sm" disabled title="Account deletion ships with billing (M7)">
            Delete account
          </button>
        </div>
      </section>
    </>
  );
}
