export type Plan = "free" | "pro" | "elite";
export type Depth = "basic" | "deep" | "advanced";
export type Timeframe = "1D" | "4H" | "1H" | "30m" | "15m";
export type InstrumentType = "Stock" | "ETF";

export type Instrument = {
  symbol: string;
  name: string;
  exchange: string;
  type: InstrumentType;
  sector: string | null;
  industry: string | null;
  currency: string;
  price: number | null;
  changePct: number | null;
  previousClose: number | null;
  quoteAsOf: string | null;
  marketCap: number | null;
  avgVolume: number | null;
  delayed: boolean;
  dataStatus: "fixture" | "unavailable";
  provider: string;
  selectable: boolean;
};

export type Entitlements = {
  plan: Plan;
  creditsPerPeriod: number;
  maxWatchlist: number;
  historyMonths: number;
  historyDays: number;
  copilotMessages: number;
  timeframes: Timeframe[];
  depths: Depth[];
  advancedDepth: boolean;
  export: boolean;
};

export type BarPoint = {
  t: string;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
};

export type BarProvenance = {
  provider: string;
  source: string;
  label: string;
  adjusted: boolean;
  delayed: boolean;
  asOf: string;
  ingestedAt: string | null;
  note: string;
};

export type BarFreshness = {
  status: "synthetic" | "delayed" | "stale" | "unknown";
  label: string;
  asOf: string;
  ageSeconds: number | null;
};

export type BarsResponse = {
  symbol: string;
  timeframe: Timeframe;
  status: "ok" | "insufficient_history";
  count: number;
  required: number;
  bars: BarPoint[];
  provenance: BarProvenance;
  freshness: BarFreshness;
  cacheHit: boolean;
};

export type Profile = {
  timezone: string;
  defaultTimeframe: Timeframe;
  defaultDepth: Depth;
  riskPerTrade: number | null;
  maxPositionPct: number;
  updatedAt: string;
};

export type Usage = {
  plan: Plan;
  creditsTotal: number;
  creditsUsed: number;
  creditsRemaining: number;
  copilotUsed?: number;
  copilotLimit?: number;
  analysesThisMonth: number;
  resetAt: string;
};

export type Me = {
  user: { id: string; email: string; name: string | null; provider?: "google" | "email" | "demo" | null };
  entitlements: Entitlements;
  profile: Profile;
};

export type WatchlistRow = Instrument & {
  position: number;
  addedAt: string;
};

export type Watchlist = {
  id: string;
  name: string;
  limit: number;
  items: WatchlistRow[];
};

export type AnalysisRow = {
  title: string;
  updatedAt: string;
  deletedAt: string | null;
  latestVersion: number;
  id: string;
  symbol: string;
  name: string;
  depth: string;
  timeframe: string;
  status: string;
  createdAt: string;
};

export type AnalysisVersion = {
  version: number;
  status: string;
  depth: string;
  timeframe: string;
  dataAsOf: string | null;
  createdAt: string;
  engineVersion: string;
  methodVersion: string | null;
  reportSchemaVersion: string | null;
  promptVersion: string | null;
  model: string | null;
  narrativeStatus: string | null;
  inputHash: string;
  outputHash: string | null;
  sectionCount: number;
  evidenceCount: number;
};

export type AnalysisNote = {
  id: string;
  body: string;
  version: number;
  createdAt: string;
};

export type AnalysisHistory = {
  items: AnalysisRow[];
  nextCursor: string | null;
  total: number;
  limit: number;
  includeDeleted: boolean;
};

export type AnalysisHistoryQuery = {
  q?: string;
  symbol?: string;
  timeframe?: Timeframe;
  depth?: Depth;
  status?: string;
  includeDeleted?: boolean;
  cursor?: string;
  limit?: number;
};

export type AnalysisEvidence = {
  id: string;
  type: string;
  value: Record<string, unknown>;
  source: string;
  observedAt: string;
  quality: string;
};

export type AnalysisSection = {
  key: string;
  title: string;
  body: string;
  status: string;
  evidenceIds: string[];
  ordinal: number;
};

export type AnalysisReportFacts = {
  timeframe: string;
  label: string;
  count: number;
  required: number;
  status: string;
  asOf: string;
  source: string;
  adjusted: boolean;
  price: { last: number; prevClose: number; changePct: number; high: number; low: number };
  trend: {
    ema20: number;
    ema50: number;
    ema200: number | null;
    ema20SlopeAtr: number;
    ema50SlopeAtr: number;
    label: string;
    score: number;
    votes: boolean[];
  };
  momentum: {
    rsi14: number;
    rsiLabel: string;
    macd: number;
    macdSignal: number;
    macdHistogram: number;
    histogramAtr: number | null;
    barsSinceCross: number | null;
  };
  volatility: { atr14: number; atrPct: number; atrPercentile: number; label: string };
  volume: {
    status: string;
    relative: number | null;
    median: number | null;
    sampleSize: number;
    required: number;
    label: string;
    note?: string;
  };
  structure: {
    label: string;
    direction: number;
    note: string;
    pivots: { index: number; confirmedIndex: number; type: string; price: number; t: string }[];
    breaks: { type: string; price: number; t: string; barsAgo: number; confirmed: boolean }[];
  };
  levels: AnalysisLevel[];
  range: {
    windowBars: number;
    high: number;
    low: number;
    highAt: string;
    lowAt: string;
    positionPct: number;
  };
};

export type AnalysisLevel = {
  id: string;
  price: number;
  role: "Resistance" | "Support";
  sources: string[];
  touches: number;
  strength: number;
  distancePct: number;
  distanceAtr: number;
  evidence: string;
};

export type AnalysisScenario = {
  title: string;
  bias: "Constructive" | "Cautious" | "Neutral";
  trigger: string;
  confirmation: string;
  invalidation: string;
  evidenceIds: string[];
};

export type AnalysisPreview = {
  dataAsOf: string | null;
  report: { facts: { price: { last: number }; volatility: { atr14: number | null } } | null } | null;
};

export type NarrativeParagraph = {
  kind: "summary" | "regime" | "structure" | "levels" | "momentum" | "multi_timeframe" | "risk_notes" | "uncertainty";
  text: string;
  evidenceIds: string[];
};

export type AnalysisNarrative = {
  status: "ok" | "unavailable";
  schemaVersion: string;
  headline?: { text: string; evidenceIds: string[] };
  paragraphs?: NarrativeParagraph[];
  provider?: string;
  model: string | null;
  promptVersion: string;
  temperature?: number;
  attempts: number;
  latencyMs: number;
  tokens?: { input: number | null; output: number | null; total: number | null };
  costUsd?: string | null;
  reason?: { code: string; message: string };
  validation: {
    status: "passed" | "failed" | "skipped";
    issues: { code: string; path: string; message: string }[];
  };
};

export type AnalysisReport = {
  schemaVersion: string;
  engineVersion: string;
  methodVersion: string;
  symbol: string;
  timeframe: Timeframe;
  timeframeLabel: string;
  depth: Depth;
  status: string;
  dataAsOf: string | null;
  inputHash: string;
  outputHash: string;
  facts: AnalysisReportFacts;
  regime: {
    status: string;
    label: string;
    score: number;
    agreement: number;
    checks: string[];
    passed: boolean[];
    note: string;
    missing: string[];
  };
  alignment: {
    status: string;
    summary: string;
    note: string;
    frames: string[];
  };
  evidenceStrength: { label: string; agreement: number; evidenceTypes: string[]; note: string };
  levels: AnalysisLevel[];
  scenarios: AnalysisScenario[];
  sections: AnalysisSection[];
  evidence: AnalysisEvidence[];
  limitations: string[];
  narrative?: AnalysisNarrative | null;
};

export type AnalysisDetail = {
  title: string;
  updatedAt: string;
  deletedAt: string | null;
  id: string;
  symbol: string;
  name: string;
  exchange: string;
  timeframe: Timeframe;
  timeframeLabel: string;
  depth: Depth;
  status: string;
  dataAsOf: string | null;
  createdAt: string;
  completedAt: string | null;
  engineVersion: string;
  methodVersion: string;
  reportSchemaVersion: string | null;
  promptVersion: string | null;
  model: string | null;
  narrativeStatus: string | null;
  inputHash: string;
  outputHash: string;
  report: AnalysisReport;
  sections: AnalysisSection[];
  evidence: AnalysisEvidence[];
  creditsCharged: number;
  idempotentReplay: boolean;
  versions: AnalysisVersion[];
  notes: AnalysisNote[];
};

export type CopilotAnswer = {
  analysisId: string;
  intent: string;
  answer: string;
  evidenceIds: string[];
  limitations: string[];
  mode: "deterministic";
  provider: string;
  disclaimer: string;
};

export type AnalysisRegenerate = {
  timeframe?: Timeframe;
  depth?: Depth;
  idempotencyKey?: string;
};

export type AnalysisCompareSection = {
  key: string;
  title: string;
  before: string | null;
  after: string | null;
};

export type AnalysisCompareEvidenceChange = {
  evidenceId: string;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
};

export type AnalysisCompare = {
  analysisId: string;
  title: string;
  fromVersion: number;
  toVersion: number;
  fromCreatedAt: string;
  toCreatedAt: string;
  changed: boolean;
  sections: AnalysisCompareSection[];
  evidenceAdded: AnalysisEvidence[];
  evidenceRemoved: AnalysisEvidence[];
  evidenceChanged: AnalysisCompareEvidenceChange[];
};

export type AnalysisCreate = {
  symbol: string;
  timeframe: Timeframe;
  depth: Depth;
  idempotencyKey: string;
};

export type SearchResponse = {
  items: Instrument[];
  total: number;
  query: string;
  universe: string;
  cacheHit: boolean;
};

export type ProfilePatch = {
  timezone?: string;
  defaultTimeframe?: Timeframe;
  defaultDepth?: Depth;
  riskPerTrade?: number | null;
  clearRiskPerTrade?: boolean;
  maxPositionPct?: number;
};

export type FieldErrors = Partial<{
  title: string;
  body: string;
  timeframe: string;
  depth: string;
  timezone: string;
  defaultTimeframe: string;
  defaultDepth: string;
  riskPerTrade: string;
  maxPositionPct: string;
  form: string;
}>;

export type SaveState = {
  status: "idle" | "success" | "error";
  message?: string;
  errors?: FieldErrors;
};
export type ProviderState = {
  configured: boolean;
  name: string;
  capabilities: string[];
  note: string;
  quotes: boolean;
  bars: string;
};

export type Meta = {
  asOf: string;
  source: string;
  label: string;
  disclaimer: string;
  engineConnected: boolean;
  engineVersion: string;
  methodVersion: string;
  universeSize: number;
  provider: ProviderState;
};
