# Pricing and Billing Model

Version: 1.0 (hypothesis, pending approval).
Status: numbers below are starting points to test in beta. They are not
commitments and must not appear in marketing as validated economics.

## 1. What a credit buys

A credit buys one analysis at a given depth. Cost is dominated by market-data
licensing and model tokens, not by storage.

| Depth | What runs | Credits | Illustrative token cost |
| --- | --- | --- | --- |
| Basic | 1 timeframe, structure, levels, momentum | 1 | $0.04 |
| Deep | 3 timeframes, alignment, scenarios | 3 | $0.12 |
| Advanced | all 5 timeframes, evidence-strength rubric, copilot follow-ups (3) | 8 | $0.30 |

Re-generation of an existing version within 24 hours costs 1 credit at the
same depth when the fact bundle is unchanged; the saving recognises that the
expensive part is data and computation, which is cached.

Copilot messages beyond the plan's included allowance cost 1 credit per 5
messages. A copilot message never costs a credit if it returns an error.

## 2. Plans

Limits live in `packages/plans/plans.json`, read by both the API and the web app.

| | Free | Pro | Elite |
| --- | --- | --- | --- |
| Monthly price | $0 | $29 | $79 |
| Annual price (per month) | - | $24 | $65 |
| Monthly credits | 5 | 60 | 200 |
| AI summary | yes | yes | yes |
| Watchlist size | 10 | 100 | 500 |
| History window | 30 days | 24 months | 36 months |
| Timeframes | 1D | 5 | 5 |
| Depths | Basic, Deep | Basic, Deep | Basic, Deep, Advanced |
| Copilot questions / month | 3 | 30 | 150 |
| Export (Markdown) | no | yes | yes |
| Support | docs | email | email, priority |

A Basic report uses 1 credit and a Deep report 3, so "5 free reports" holds only
for Basic ones. Reports older than the history window (by last change) are hidden,
not deleted, and return on upgrade. A refused copilot question costs nothing. A
saved-analysis cap is not enforced. Prices are not yet offered for sale.

Annual plans include two bonus months, granted as credits at renewal, not as
a discounted first invoice.

## 3. Gross margin sketch

Per Pro user at 60 credits per month with a mixed depth (60% basic, 30% deep,
10% advanced):

- Credits consumed: 36 basic + 18 deep + 8 advanced = 62 credit-equivalents.
- Model cost: 36 x $0.04 + 6 x $0.12 + 1 x $0.30 = $2.46.
- Data cost allocation: $1.00-$4.00 depending on the eventual license.
- Infrastructure: ~$0.50.
- Gross margin at $29: roughly 75-85% before support and payment fees.

These are assumptions to validate, not results. If blended model cost exceeds
$0.35 per credit-equivalent, revisit depth mapping before raising prices.

## 4. Credit mechanics

1. On request, the API validates the entitlement and inserts a reservation
   with a unique idempotency key.
2. On success, the reservation commits to the append-only ledger.
3. On failure, the reservation is released and the user sees no charge.
4. Reservations expire after 30 minutes and are reconciled by a scheduled job.
5. Balances are derived from the ledger. No row is edited in place.
6. Plan credits reset on the billing anchor date, not the calendar month.
7. Purchased credit packs (Elite only, later) never expire while subscribed.

Status codes per analysis: `reserved`, `committed`, `released`,
`refunded`. A ledger line is immutable; corrections are new lines.

## 5. Stripe flow

- Products and prices are created in Stripe; identifiers are stored in config,
  never hardcoded in components.
- Checkout: `POST /v1/billing/checkout` with a server-created customer and
  price id. Success URL never grants access; it only redirects.
- Webhooks verified with the signing secret over the raw body.

| Event | Action |
| --- | --- |
| `checkout.session.completed` | Link the Stripe customer, grant the plan after subscription retrieval |
| `customer.subscription.created/updated` | Sync status, period, and prices; grant or revoke entitlements |
| `customer.subscription.deleted` | Downgrade at period end, keep history read-only |
| `invoice.paid` | Extend the period, reset credits |
| `invoice.payment_failed` | Enter dunning, notify, keep access for a grace period |
| `charge.refunded` | Record refund, adjust entitlements if the period is voided |
| `charge.dispute.created` | Freeze the account pending review, notify support |

- Every event is stored with its id; processing is idempotent.
- A reconciliation job compares Stripe subscriptions with local entitlements
  daily and alerts on drift.
- A status endpoint reports each user's effective entitlements so support can
  see the same truth as the app.

## 6. Cancellation, refunds, and failures

- Cancellation is self-serve and immediate; access continues to the end of the
  paid period.
- Refund policy: 14 days for the first payment, no refund for credits already
  consumed, disputes handled case by case.
- Failed payment: 3 retries over 14 days, in-app and email notice, then
  downgrade.
- Downgrade keeps data; it removes access to features and caps history
  retention at the new plan's window, never deleting silently.
- Deleting an account cancels the subscription first.

## 7. Abuse controls

- One free plan per verified email and per payment fingerprint.
- Server-side rate limits per account and IP.
- Anomaly alerts for credit consumption far above the cohort median.
- Manual review before bulk refunds.

## 8. What to measure before changing prices

- Conversion from free to paid.
- Credits per active user per month and depth mix.
- Model cost per committed credit.
- Churn by plan and by credit exhaustion.
- Share of runs hitting limits (a high share suggests the free tier is too
  generous; a very low share suggests the limit is invisible).

Change prices only after four weeks of data with at least 100 paying users or
an explicit early decision from the owner; document the reason either way.

## 9. Tax and legal notes

- Tax handling depends on the merchant country and customer location; Stripe
  Tax is optional and must be configured before launch if required.
- Invoices must name the legal entity, address, tax id, and period.
- The pricing page must show that credits are for analysis, not for advice or
  trading, and that no financial returns are implied.
- All amounts are exclusive of applicable tax unless stated otherwise.
