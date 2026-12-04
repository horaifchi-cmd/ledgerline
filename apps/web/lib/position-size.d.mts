export type SizeInput = {
  accountSize: number | null;
  riskMode: "percent" | "amount";
  riskValue: number | null;
  entry: number | null;
  stop: number | null;
  target?: number | null;
  direction?: "long" | "short";
};
export type SizeResult = {
  riskBudget: number;
  riskAmount: number;
  riskPercent: number;
  perShareRisk: number;
  shares: number;
  positionValue: number;
  accountPercent: number;
  rMultiple: number | null;
  reward: number | null;
};
export const RISK_WARNING_PERCENT: number;
export const ATR_MULTIPLES: number[];
export function parseAmount(text: string): number | null;
export function sizePosition(input: SizeInput): { ok: false; errors: Record<string, string> } | { ok: true; warnings: string[]; result: SizeResult };
export function atrStops(entry: number, atr: number, direction?: "long" | "short"): { multiple: number; stop: number }[];
export function normalizeTicker(text: string): string;
