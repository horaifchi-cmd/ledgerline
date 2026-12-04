"""Measure real narration cost and pass rate per depth. This spends money.

    ENV_FILE=.env python -m app.tools.measure_narration --runs 10

Builds deterministic reports on synthetic bars for different symbols, narrates
each through the configured provider (subject to the monthly budget), and prints
averages. Nothing is stored except the spend records.
"""

from __future__ import annotations

import argparse
from collections import Counter

from ledgerline_analytics import Bar, analyze

from ..config import settings
from ..narration import generate_narrative
from ..providers.fixture_bars import generate_bars
from ..quotes import reference_for
from ..timeframes import TIMEFRAMES

SYMBOLS = ("AAPL", "MSFT", "NVDA", "SPY", "QQQ", "JPM", "XOM", "UNH", "AMZN", "GOOGL", "META", "TSLA")
DEPTH_FRAMES = {"basic": ("1D",), "deep": ("1D", "4H", "1H"), "advanced": tuple(TIMEFRAMES)}


def demo_report(symbol: str, depth: str) -> dict:
    quote = reference_for(symbol)
    if quote is None:
        raise ValueError(f"no demo quote for {symbol}")
    frames = {
        timeframe: [
            Bar(t=b.ts, o=b.open, h=b.high, l=b.low, c=b.close, v=b.volume, source="fixture-synthetic", adjusted=True)
            for b in generate_bars(symbol, timeframe, quote.price, quote.avg_volume)
        ]
        for timeframe in DEPTH_FRAMES[depth]
    }
    return analyze(symbol, "1D", depth, frames).payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=int, default=10, help="reports per depth")
    args = parser.parse_args(argv)
    if not settings.ai_configured:
        print("No model provider is configured. Set AI_PROVIDER, AI_MODEL and AI_API_KEY.")
        return 2
    symbols = [symbol for symbol in SYMBOLS if reference_for(symbol)]
    print(f"model {settings.ai_model}; {args.runs} reports per depth")
    for depth in DEPTH_FRAMES:
        rows = [generate_narrative(demo_report(symbols[i % len(symbols)], depth)).narrative for i in range(args.runs)]
        called = [row for row in rows if row["attempts"]]
        if not called:
            print(f"{depth}: no calls made ({rows[0]['reason']['code']})")
            continue
        def mean(values: list[float]) -> str:
            return f"{sum(values) / len(values):.6g}" if values else "n/a"
        codes = Counter(row["reason"]["code"] for row in rows if row["status"] != "ok")
        issues = Counter(i["code"] for row in rows for i in row["validation"]["issues"])
        print(
            f"{depth}: passed {sum(r['status'] == 'ok' for r in rows)}/{len(rows)}"
            f" | avg input tokens {mean([r['tokens']['input'] for r in called if r['tokens']['input'] is not None])}"
            f" | avg output tokens {mean([r['tokens']['output'] for r in called if r['tokens']['output'] is not None])}"
            f" | avg cost USD {mean([float(r['costUsd']) for r in called if r['costUsd']])}"
            f" | avg attempts {mean([r['attempts'] for r in called])}"
            f" | failures {dict(codes)} | validator issues {dict(issues)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
