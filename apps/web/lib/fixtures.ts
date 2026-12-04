import data from "../../../packages/fixtures/instruments.json";

export type Instrument = {
  symbol: string;
  name: string;
  exchange: string;
  type: string;
  sector: string;
  industry: string;
  price: number;
  changePct: number;
  marketCap: number | null;
  avgVolume: number;
};

export type AnalysisRow = {
  id: string;
  symbol: string;
  title: string;
  createdAt: string;
  depth: string;
  status: string;
  sections: number;
};

export const fixtureMeta = {
  asOf: data.asOf,
  source: data.source,
  label: data.label,
};

export const instruments: Instrument[] = data.instruments;
export const watchlistSymbols: string[] = data.watchlist;
export const indices = data.indices;
export const analyses: AnalysisRow[] = data.analyses;
export const usage = data.usage;

export function findInstrument(symbol: string): Instrument | undefined {
  return instruments.find((i) => i.symbol === symbol.toUpperCase());
}

export function searchInstruments(query: string, limit = 20): Instrument[] {
  const q = query.trim().toLowerCase();
  if (q.length === 0) return [];
  return instruments
    .filter(
      (i) =>
        i.symbol.toLowerCase().startsWith(q) ||
        i.name.toLowerCase().includes(q),
    )
    .sort((a, b) => {
      const aStart = a.symbol.toLowerCase().startsWith(q) ? 0 : 1;
      const bStart = b.symbol.toLowerCase().startsWith(q) ? 0 : 1;
      return aStart - bStart || a.symbol.localeCompare(b.symbol);
    })
    .slice(0, limit);
}