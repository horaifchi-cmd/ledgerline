import data from "../../../packages/plans/plans.json";

export type PlanKey = "free" | "pro" | "elite";
export const PLANS = data;

/** Billing-page bullet points, derived from the limits the API enforces. */
export function planFeatures(key: PlanKey): string[] {
  const plan = PLANS[key];
  const depth: Record<string, string> = { basic: "Basic", deep: "Deep", advanced: "Advanced" };
  const depths = plan.depths.filter((item) => item !== "advanced" || plan.advancedDepth).map((item) => depth[item]);
  return [
    `${plan.credits} credits / month`,
    plan.aiNote ? "AI summary included" : "No AI summary",
    `${plan.timeframes.length === 1 ? "Daily (1D)" : `${plan.timeframes.length} timeframes`} · ${depths.join(", ")}`,
    `${plan.copilotMessages} copilot questions / month`,
    `${plan.watchlist} watchlist names`,
    plan.historyDays <= 31 ? `${plan.historyDays}-day history` : `${Math.round(plan.historyDays / 30.4)}-month history`,
    ...(plan.export ? ["Markdown export"] : []),
  ];
}

export function planPrice(key: PlanKey): { price: string; cadence: string } {
  const plan = PLANS[key];
  if (plan.monthlyUsd === 0) return { price: "$0", cadence: "forever" };
  return { price: `$${plan.monthlyUsd}`, cadence: `per month · $${plan.annualMonthlyUsd} annual` };
}
