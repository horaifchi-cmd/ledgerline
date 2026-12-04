/** User-facing wording, in one place so it can be edited without touching components. */
export const COPY = {
  meta: {
    description: "Evidence-based research on selected US stocks and ETFs. No orders, no advice.",
  },
  data: {
    bannerTitle: "Demo data.",
    banner: "Prices are sample values for preview, not live market data.",
    chip: "Demo data",
    chipTitle: "Sample prices. No live market data is connected.",
    quoteMeta: "demo data",
    noQuote: "no price available",
    disclaimer: "Demo data. Not live market data, not a recommendation, and not investment advice.",
    tableCaption: "Demo data: sample prices, not live market data.",
    footnote: "Prices are sample values for preview.",
  },
  research: "Research only · not investment advice",
  notFound: {
    eyebrow: "404",
    body: "We couldn't find that page or ticker. Ledgerline covers selected US stocks and ETFs.",
  },
  billing: {
    intro: "Your credit history can only be added to, never edited. Paid plans aren't open yet, so nothing here can charge you.",
    balanceNote: "No payment method is stored. If a report fails, you aren't charged.",
    historyTitle: "Credit history",
    historyLede: "Corrections appear as new entries. Past entries never change.",
    historyEmptyTitle: "Detailed statements are coming.",
    historyEmpty: "Your balance above is current. A line-by-line statement arrives with paid plans.",
    plansLede: "Paid plans aren't open yet. Prices shown may change before they are.",
    plansBadge: "Not open yet",
    plansNote: "You can't change plans yet.",
    soon: "Available when paid plans open",
  },
  home: {
    tracked: "Every figure shows where it comes from.",
    watchlistNote: "Prices are sample values.",
    usageNote: "Paid plans aren't open yet; nothing here can charge you.",
    recentEmpty: "Pick a stock or ETF and generate your first report. Each one is saved exactly as it was made.",
    how: "How Ledgerline works",
    cards: [
      { title: "Evidence first", body: "Every finding in a report points to the figure behind it. Open any tag to check it." },
      { title: "Plain summaries", body: "A short written summary appears when it passes checks against the report's own numbers." },
      { title: "Research only", body: "No orders, no broker connection, no price targets and no advice." },
    ],
  },
  analyses: {
    emptyLibrary: "Pick a stock or ETF and generate a report from its chart. Credits are used only when a report is saved.",
    coverageNote: "These are the stocks and ETFs Ledgerline covers. Prices are sample values. Ledgerline never places orders.",
  },
  search: {
    intro: "Search the stocks and ETFs Ledgerline covers. Prices shown are sample values.",
  },
  history: {
    intro: "Every report and version you've saved. Search by title, symbol, timeframe, depth or status. Each report keeps the figures it was made with.",
    footnote: "Versions, notes and exports stay with each report. Deleted reports can be restored.",
  },
  chart: {
    summary: "Price bars with 20 and 50 period averages and the levels found in them. Drag or point to read a bar; use the controls to pan and zoom.",
    tooShort: "The chart shows what is stored. Readings that need more history stay unavailable.",
    strengthBadge: "Strength 1–4",
    scenarioBadge: "Conditions",
    evidenceNote: "Each written finding points to one of these tags.",
    context: "Counts four trend checks, with a note when the trading range is unusually tight.",
    levelsNote: "Levels close together are merged and ranked by how often price tested them. Distances are not trade suggestions.",
    previewTitle: "This is a preview",
    preview: "Generate a report to save these findings with the evidence behind each one.",
    pageNote: "Research only. Reports are built from the price bars shown, and any written summary is checked against them. Ledgerline never places orders.",
    needHistory: "There isn't enough price history yet, so no levels or scenarios are shown.",
    generating: "Building your report…",
  },
  generate: {
    timeframe: "Timeframe",
    depth: "Depth",
    button: "Generate report",
    note: "You're charged only after the report is saved.",
    timeframes: { "1D": "Daily", "4H": "4 hours", "1H": "1 hour", "30m": "30 minutes", "15m": "15 minutes" } as Record<string, string>,
    depths: { basic: "Basic", deep: "Deep", advanced: "Advanced" } as Record<string, string>,
  },
  calculator: {
    title: "Position size calculator",
    description: "Work out how many whole shares fit your risk: dollar risk, position value, share of account and risk-to-reward.",
    heading: "Risk calculator",
    intro: "Choose what you're prepared to lose, then see how many whole shares fit.",
    disclaimer: "Research tool · not investment advice",
    empty: "Fill in account size, risk, entry and stop to see the size.",
    ctaGeneric: "Get evidence-based reports — 5 free a month",
    ctaTicker: (ticker: string) => `Get the full evidence-based report on ${ticker} — 5 free reports a month`,
    ctaNote: "Free includes 5 credits a month. A Basic report uses 1, a Deep report 3.",
    atrSignedOut: (ticker: string) => `Sign in free to see the daily ATR for ${ticker} and stop presets.`,
    atrUnknown: "That ticker isn't one Ledgerline covers, or there isn't enough history for it.",
    atrNote: "Demo data. ATR is the average daily range over 14 bars; presets are distances, not suggestions.",
  },
  report: {
    exportNote: "Download this report as a Markdown file, with its sources and disclaimer.",
    integrity: "Each saved version keeps its own figures and evidence.",
    versions: "Version history",
    noAdvice: "Scenarios are conditions to watch, never predictions, price targets or orders.",
    summaryLabel: "Checked against this report",
  },
  copilot: {
    badge: "Answers only from this report",
    intro: "Ask about this report. Answers come from its findings and show the evidence. No advice, targets or predictions.",
    counter: "from this report only",
  },
  settings: {
    preferences: "Applied to your new reports.",
    savedBadge: "Saved",
    dataTitle: "Market data",
    dataLede: "What the prices on this site are.",
    deletion: "Account deletion isn't available yet.",
    planNote: "Your plan sets these limits.",
  },
} as const;

/** Internal source identifiers are never shown to readers. */
export function sourceLabel(source: string): string {
  return /fixture|synthetic/i.test(source) ? "demo data" : source;
}
