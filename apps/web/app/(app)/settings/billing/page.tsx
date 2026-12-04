import { getMe, getUsage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { Badge, Eyebrow } from "@/components/ui";
import { IconInfo, IconLock } from "@/components/icons";

export const metadata = { title: "Billing" };

const PLANS = [
  {
    id: "free",
    name: "Free",
    price: "$0",
    cadence: "forever",
    features: ["5 credits / month", "1 timeframe", "10 watchlist names", "30-day history", "No narrative"],
  },
  {
    id: "pro",
    name: "Pro",
    price: "$29",
    cadence: "per month · $24 annual",
    features: ["60 credits / month", "5 timeframes", "100 watchlist names", "24-month history", "30 copilot messages", "Markdown export"],
  },
  {
    id: "elite",
    name: "Elite",
    price: "$79",
    cadence: "per month · $65 annual",
    features: ["200 credits / month", "Advanced depth", "500 watchlist names", "36-month history", "150 copilot messages", "Priority support"],
  },
];

const resetFmt = new Intl.DateTimeFormat("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });

export default async function BillingPage() {
  const [me, usage] = await Promise.all([getMe(), getUsage()]);
  const pct = usage.creditsTotal > 0 ? (usage.creditsUsed / usage.creditsTotal) * 100 : 0;

  return (
    <>
      <div className="page-head">
        <div className="grow">
          <Eyebrow>Billing · {usage.plan}</Eyebrow>
          <h1 className="display">
            Credits, <em>counted plainly.</em>
          </h1>
          <p className="sub">
            Balances are computed from an append-only usage ledger, never edited in place.
            Payments, invoices, and plan changes are not connected; this page cannot charge a
            card or move a balance.
          </p>
        </div>
        <div className="head-actions">
          <button type="button" className="btn" disabled title="Billing portal arrives with payments (M7)">
            Manage billing
          </button>
        </div>
      </div>

      <div className="panel surface-light section" aria-labelledby="current-heading">
        <div className="panel-head">
          <div>
            <h2 id="current-heading">Current period</h2>
            <p className="lede">
              {usage.plan} plan · resets {resetFmt.format(new Date(usage.resetAt))}
            </p>
          </div>
          <Badge tone="accent">{usage.plan}</Badge>
        </div>

        <div className="billing-stats">
          <div>
            <span className="label">Credits left</span>
            <div className="big num">{usage.creditsRemaining} <small>/ {usage.creditsTotal}</small></div>
          </div>
          <div>
            <span className="label">Committed</span>
            <div className="big num">{usage.creditsUsed} <small>this period</small></div>
          </div>
          <div>
            <span className="label">Analyses</span>
            <div className="big num">{usage.analysesThisMonth} <small>runs</small></div>
          </div>
          <div>
            <span className="label">Watchlist limit</span>
            <div className="big num">{me.entitlements.maxWatchlist} <small>names</small></div>
          </div>
        </div>

        <div className="meter-head" style={{ marginTop: 22 }}>
          <span>Period usage</span>
          <b className="num">{usage.creditsUsed} / {usage.creditsTotal}</b>
        </div>
        <div className="meter" role="img" aria-label={usage.creditsUsed + " of " + usage.creditsTotal + " credits used"}>
          <span style={{ width: Math.min(100, pct) + "%" }} />
        </div>
        <p className="panel-note">
          <IconInfo size={12} /> No payment method is stored. Balance is a SQL aggregate over
          committed ledger lines; reservations are released when a run fails.
        </p>
      </div>

      <div className="panel surface-light section" aria-labelledby="ledger-heading">
        <div className="panel-head">
          <div>
            <h2 id="ledger-heading">Credit ledger</h2>
            <p className="lede">Immutable lines. Corrections are new lines, never edits.</p>
          </div>
          <Badge>0 lines</Badge>
        </div>
        <div className="empty empty-ledger">
          <div className="big">No ledger lines.</div>
          <p>
            Nothing has been committed this period. A line appears only when an analysis
            actually runs and charges credits after its report is stored.
          </p>
        </div>
        <p className="panel-note">
          <IconLock size={12} /> The ledger endpoint is intentionally not exposed yet; the
          balance above is the aggregate the API serves. Detailed statements ship with
          payments in M7.
        </p>
      </div>

      <div className="panel surface-light section" aria-labelledby="plans-heading">
        <div className="panel-head">
          <div>
            <h2 id="plans-heading">Plans</h2>
            <p className="lede">Pricing is a hypothesis, not a validated result. Annual includes two bonus months.</p>
          </div>
          <Badge tone="warn">Checkout not open</Badge>
        </div>
        <div className="plan-grid">
          {PLANS.map((plan) => {
            const current = plan.id === usage.plan;
            return (
              <div key={plan.id} className={"plan" + (current ? " current" : "")}>
                <div className="tier">{plan.name}</div>
                <div className="price num">{plan.price} <small>/ mo</small></div>
                <div className="cadence">{plan.cadence}</div>
                <ul>
                  {plan.features.map((feature) => <li key={feature}>{feature}</li>)}
                </ul>
                <button
                  type="button"
                  className={"btn btn-sm" + (current ? " btn-primary" : "")}
                  disabled
                  title={current ? "Current plan" : "Plan changes open with payments (M7)"}
                >
                  {current ? "Current plan" : "Change plan"}
                </button>
              </div>
            );
          })}
        </div>
        <p className="panel-note">
          <IconLock size={12} /> No checkout URL, webhook, or entitlement sync exists. The
          plan on your account is set server-side.
        </p>
      </div>

      <p className="provenance" style={{ borderTop: 0, paddingTop: 0 }}>
        <span><b>Tax</b> amounts exclude applicable tax</span>
        <span><b>Usage snapshot</b> {formatTimestamp(new Date().toISOString())}</span>
        <span style={{ marginLeft: "auto" }}>Credits are for analysis, not advice or trading</span>
      </p>
    </>
  );
}
