import { getMe, getUsage } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import { Badge, Eyebrow } from "@/components/ui";
import { IconInfo, IconLock } from "@/components/icons";
import { COPY } from "@/lib/copy";

export const metadata = { title: "Billing" };

const PLANS = [
  {
    id: "free",
    name: "Free",
    price: "$0",
    cadence: "forever",
    features: ["5 credits / month", "1 timeframe", "10 watchlist names", "30-day history"],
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
          <p className="sub">{COPY.billing.intro}</p>
        </div>
        <div className="head-actions">
          <button type="button" className="btn" disabled title={COPY.billing.soon}>
            Manage billing
          </button>
        </div>
      </div>

      <div className="panel panel-dark section" aria-labelledby="current-heading">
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
            <span className="label">Used</span>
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
          <IconInfo size={12} /> {COPY.billing.balanceNote}</p>
      </div>

      <div className="panel panel-dark section" aria-labelledby="ledger-heading">
        <div className="panel-head">
          <div>
            <h2 id="ledger-heading">{COPY.billing.historyTitle}</h2>
            <p className="lede">{COPY.billing.historyLede}</p>
          </div>
        </div>
        <div className="empty empty-ledger">
          <div className="big">{COPY.billing.historyEmptyTitle}</div>
          <p>{COPY.billing.historyEmpty}</p>
        </div>
      </div>

      <div className="panel panel-dark section" aria-labelledby="plans-heading">
        <div className="panel-head">
          <div>
            <h2 id="plans-heading">Plans</h2>
            <p className="lede">{COPY.billing.plansLede}</p>
          </div>
          <Badge tone="warn">{COPY.billing.plansBadge}</Badge>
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
                  title={current ? "Current plan" : COPY.billing.soon}
                >
                  {current ? "Current plan" : "Change plan"}
                </button>
              </div>
            );
          })}
        </div>
        <p className="panel-note">
          <IconLock size={12} /> {COPY.billing.plansNote}</p>
      </div>

      <p className="provenance" style={{ borderTop: 0, paddingTop: 0 }}>
        <span><b>Tax</b> amounts exclude applicable tax</span>
        <span><b>Usage snapshot</b> {formatTimestamp(new Date().toISOString())}</span>
        <span style={{ marginLeft: "auto" }}>Credits are for analysis, not advice or trading</span>
      </p>
    </>
  );
}
