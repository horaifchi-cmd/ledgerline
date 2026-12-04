# Analytics Methodology

Version: 1.0 (proposal, pending approval).
Scope: US-listed stocks and ETFs. Bar close only. No order execution.

This document is the deterministic contract for `packages/analytics`. It exists
because the repository has no technical-analysis engine: every rule below is
net-new work and must be specified before it is coded. If a rule is not here,
the engine must not compute it, and the report must not claim it.

## 1. Principles

1. **Facts are computed, prose is narrated.** The engine produces a versioned
   fact bundle. The model receives it read-only and may not add numbers.
2. **No prediction.** The engine describes what price has done and what would
   invalidate a reading. It does not forecast a target.
3. **No invented probability.** There are no confidence percentages, win
   rates, or expected returns unless they are computed from a documented
   sample and shown with that sample size. The MVP shows none.
4. **No repainting.** Only closed bars are used. A pivot is confirmed only
   after the required bars on both sides have closed.
5. **Missing data is a result.** Insufficient history, a provider gap, or a
   stale quote produces an explicit status, never a fallback estimate.
6. **Everything is reproducible.** Same inputs, engine version, and parameters
   produce the same output hash.

## 2. Inputs and normalization

Inputs: adjusted OHLCV bars, instrument metadata (tick size, currency, session
calendar, lot support), and the analysis timestamp.

Normalization rules:

- Store timestamps in UTC; render in the instrument's exchange timezone.
- Use split- and dividend-adjusted series for indicator continuity; keep the
  raw series available for display so a user can see the difference.
- Drop bars with null or non-positive prices; flag zero-volume bars but keep
  them for structure continuity.
- Deduplicate by (symbol, timeframe, timestamp). Reject bars from mixed
  providers in one series.
- A bar set is **complete** when it covers the requested range with no gap
  larger than one bar interval inside regular session hours.
- Intraday bars are aggregated from the provider's base interval, not from
  ticks. Aggregation is left-closed and labeled by bar open time.

Minimum history before a section is allowed to render:

| Timeframe | Bars required | Approx. calendar |
| --- | --- | --- |
| 1D | 260 | 1 year |
| 4H | 260 | ~9 months |
| 1H | 260 | ~2 months |
| 30m | 260 | ~1 month |
| 15m | 260 | ~2 weeks |

Below the minimum, the section returns `insufficient_history` with the count
found and the count required. It does not compute a shorter-window substitute.

## 3. Indicators

All indicators are computed on closed bars, with these exact parameters. The
warm-up period is the number of bars required before the first valid value.

### 3.1 Moving averages

- SMA(n): arithmetic mean of the last n closes. n = 20, 50, 200.
- EMA(n): `k = 2 / (n + 1)`, seeded with the SMA of the first n closes.
  n = 20, 50.
- Slope: `(MA[t] - MA[t-5]) / ATR14[t]`, in ATR units over five bars. A slope
  is "rising" when > +0.10, "falling" when < -0.10, otherwise "flat". These
  thresholds are parameters, not truths; they live in one config object and
  are stamped into the engine version.

### 3.2 RSI(14)

Wilder smoothing:

```
gain = max(close - prev_close, 0)
loss = max(prev_close - close, 0)
avg_gain = (avg_gain_prev * 13 + gain) / 14
avg_loss = (avg_loss_prev * 13 + loss) / 14
RSI = 100 - 100 / (1 + avg_gain / avg_loss)
```

When `avg_loss == 0`, RSI is 100. When both are zero, RSI is 50 and the
section is marked `flat_series`. Bands: 70 / 30. RSI is context, never a
standalone buy or sell signal.

### 3.3 MACD(12, 26, 9)

`MACD = EMA12 - EMA26`; signal = EMA9 of MACD; histogram = MACD - signal.
Report the histogram value in ATR units and the number of bars since the last
signal-line cross. Do not describe a cross as a prediction.

### 3.4 ATR(14)

True range = max(high - low, |high - prev_close|, |low - prev_close|).
ATR uses Wilder smoothing, same recurrence as RSI. Report ATR in price and as
a percentage of close.

Volatility classification uses the percentile of ATR% within the trailing 252
daily bars (or the available sample, minimum 120):

| Percentile | Label |
| --- | --- |
| < 20 | compressed |
| 20-79 | normal |
| 80-94 | elevated |
| >= 95 | extreme |

This is a description of realized range, not a risk forecast.

### 3.5 Relative volume

For daily bars: `volume / median(volume, 20)`. For intraday bars: compare each
bar with the median volume of the same time-of-day bucket over the prior 20
sessions. Require at least 15 buckets; otherwise mark `insufficient_history`.
Report `0.5x`, `1.0x`, and so on, with the sample size in the fact bundle.

### 3.6 Range position

Position in the trailing 52-week range: `(close - low52) / (high52 - low52)`.
Require 200 daily bars. Show the high and low dates. A range position is not a
valuation statement.

## 4. Market structure

### 4.1 Swing pivots

A bar is a swing high when its high is strictly greater than the highs of the
three bars before and the three bars after it. Swing low is the mirror. The
pivot is confirmed only when the third bar after it has closed. Equal highs do
not create a pivot; the earlier bar wins.

### 4.2 Sequence

Walk confirmed pivots in time order and label each as HH, HL, LH, or LL against
the prior pivot of the same type. Then classify the last confirmed structure:

| Condition | Label |
| --- | --- |
| Last two highs rising and last two lows rising | uptrend |
| Last two highs falling and last two lows falling | downtrend |
| Highs falling while lows rising (or the reverse) | contracting |
| Otherwise, with at least 4 pivots | range |
| Fewer than 4 pivots | undetermined |

### 4.3 Break of structure

A break occurs when a **close** is beyond the last confirmed pivot by at least
`0.25 * ATR14` for that timeframe. An intrabar wick is not a break. Record the
break bar, the pivot price, and the distance in ATR. A failed break (close back
inside within 3 bars) is recorded as `failed_break`; it is a distinct fact,
not a reversal prediction.

## 5. Levels

A level is a price with a documented source and a status. The engine emits at
most 12 levels per timeframe, ranked by the strength rubric.

Sources:

- Prior day high, low, close; prior week high, low, close.
- Session open and the first 30-minute range (intraday only, when data exists).
- Session VWAP (from the first regular-session bar).
- 52-week high and low.
- Confirmed swing pivots, clustered when within `0.5 * ATR14`; the cluster
  price is the volume-weighted mean of its members.
- Round numbers are not levels unless they coincide with one of the above.

Level status: `untested`, `tested` (price came within 0.1 ATR), `broken`
(close beyond by 0.25 ATR), `reclaimed` (broken then closed back across).

Strength rubric (0-4), shown as a label not a score:

- +1 confluence: two or more independent sources within 0.5 ATR.
- +1 recency: formed within the last 20 bars of the timeframe.
- +1 reaction: at least two closes reversed away from the level.
- +1 volume: the forming bar's volume >= 1.5x relative volume.

Labels: 0-1 weak, 2 moderate, 3-4 strong. The rubric is descriptive; it is not
a probability that the level holds.

## 6. Regime classification

Rule-based, no ML. Inputs: the last closed 1D, 4H, and 1H bars.

Step 1, per timeframe trend vote:

- `+1` if close > EMA50 and EMA50 slope > +0.10.
- `-1` if close < EMA50 and EMA50 slope < -0.10.
- `0` otherwise.

Step 2, alignment: count how many of the three timeframes agree with the sign
of the sum. Agreement requires the same sign, not merely non-opposition.

Step 3, classify:

| Condition | Regime |
| --- | --- |
| Sum >= +2 and agreement >= 2 | uptrend |
| Sum <= -2 and agreement >= 2 | downtrend |
| |sum| <= 1 and 1D ATR% percentile < 80 | range |
| Any other combination with complete data | transition |
| Any timeframe missing or below minimum | insufficient_evidence |

Volatility and volume are overlays, not regimes: `compressed`, `normal`,
`elevated`, `extreme`, and `participation_above/below_normal`.

The report must state the votes and the agreement count. "Uptrend" alone is
not acceptable output.

## 7. Multi-timeframe alignment

For each pair of timeframes, compute agreement on structure label and EMA50
side. Emit a 3x3 matrix with `aligned`, `conflicting`, or `unknown`. Summarize:

- `aligned_up`: 1D and 4H uptrend, 1H not downtrend.
- `aligned_down`: mirror.
- `mixed`: anything else with complete data.
- `unknown`: incomplete data.

Conflicts are shown, not averaged away. A 1H uptrend inside a 1D downtrend is
a countertrend bounce, and the copy must say so rather than blending the two.

## 8. Scenarios

A scenario is a conditional statement about structure, not a forecast. Every
scenario contains:

- `direction`: up, down, or neutral.
- `trigger`: the price or structure event that would make it active.
- `confirmation`: what must also be true (close beyond, volume, higher
  timeframe agreement).
- `invalidation`: the price or structure event that kills it.
- `evidence_ids`: the facts it rests on.
- `what_would_change`: the specific observation that would revise the view.

Rules:

- At least one scenario in each direction, or an explicit "no valid setup"
  statement.
- No target prices. No probabilities. No time estimates such as "within 3
  days".
- Invalidation must be a price or structure fact, never "if sentiment changes".
- Scenarios are generated by rule templates from the fact bundle, then
  narrated. The model may not add a scenario.

## 9. Evidence strength

A presentational label derived from explicit inputs, never a percentage:

| Label | Conditions (all must hold) |
| --- | --- |
| strong | >= 3 independent evidence types agree; data complete; 1D and 4H aligned; latest bar within 1 session |
| moderate | 2 evidence types agree; data complete; at least one higher timeframe agrees |
| weak | 1 evidence type, or a single timeframe only, or data with minor gaps |
| conflicting | evidence types disagree, or timeframes conflict |
| insufficient | missing data, below minimum history, or stale beyond the freshness limit |

Evidence types: trend, structure, level reaction, momentum, volatility,
volume. Independent means they are not derived from the same series in the
same way. The rubric is deterministic and testable.

## 10. Risk calculator

Inputs: account equity, risk percent per trade, entry, stop, instrument tick
size and lot size, optional max position percent.

```
risk_per_share = abs(entry - stop)
risk_budget    = equity * risk_pct / 100
raw_shares     = risk_budget / risk_per_share
capped_shares  = min(raw_shares, equity * max_position_pct / 100 / entry)
shares         = floor_to_lot(capped_shares, lot_size)
notional       = shares * entry
actual_risk    = shares * risk_per_share
r_multiple     = (target - entry) / risk_per_share   # only if a target is given
```

Rules:

- Stop must be on the correct side of entry; otherwise `invalid_stop`.
- `shares == 0` when the budget cannot buy one lot; report the shortfall.
- Round money with decimal arithmetic, never floats for display.
- Fees and slippage are separate, explicit inputs; never silently assumed.
- No target is required. Without one, R multiple is omitted, not invented.

Worked example (hypothetical, for test fixtures only): equity $10,000, risk
1%, entry $100.00, stop $95.00, max position 25%, lot 1.
Risk budget $100, risk/share $5, raw 20 shares, cap 25 shares, final 20
shares, notional $2,000, actual risk $100, 1R.

## 11. Report contract

Every section returns:

```
{
  "status": "ok" | "insufficient_history" | "insufficient_evidence" |
            "provider_error" | "stale_data",
  "as_of": "ISO-8601 UTC",
  "timeframe": "1D",
  "facts": {...},
  "evidence": [{"id": "ev_...", "type": "...", "value": ..., "source": "..."}],
  "limitations": ["..."]
}
```

A section with a non-ok status renders its reason and no prose. The narrative
may reference only evidence IDs present in the bundle. A missing section lowers
the report's completeness, which is displayed as "4 of 7 sections" rather than
hidden.

## 12. Versioning and change control

- `engine_version`: semver of the analytics package.
- `method_version`: hash of this document plus the parameter config.
- `data_version`: provider, feed, and adjustment method.
- `prompt_version` and `model`: recorded per analysis version.

Any change to a threshold, formula, or classification rule requires:

1. A changelog entry with the old and new behavior.
2. A golden-test update with a before/after fixture.
3. A note in the report's method disclosure.
4. Re-running the regression suite over the stored fixtures.

Silent changes are a release blocker.

## 13. What the engine will not do

- Predict a price, target, or date.
- Output a probability of success or a confidence percentage.
- Infer intent from 13F holdings (the data is 45+ days stale and long-only
  US-listed by design).
- Treat a single indicator as a signal.
- Fill missing bars, interpolate, or backfill from another provider.
- Rank "best stocks" for a user or personalize a recommendation.
- Claim an edge, accuracy, or historical performance.
