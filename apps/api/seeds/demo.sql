-- Local demo seed. Never run against production.
BEGIN;

INSERT INTO users (id, email, name, email_verified_at)
VALUES ('00000000-0000-4000-8000-000000000001', 'demo@ledgerline.local', 'Alex Morgan', now())
ON CONFLICT DO NOTHING;

UPDATE users SET auth_provider = 'demo' WHERE id = '00000000-0000-4000-8000-000000000001';

INSERT INTO profiles (user_id)
VALUES ('00000000-0000-4000-8000-000000000001')
ON CONFLICT DO NOTHING;

INSERT INTO entitlements (user_id, plan, credits_per_period, max_watchlist, history_months, features)
VALUES (
  '00000000-0000-4000-8000-000000000001',
  'pro',
  60,
  100,
  24,
  '{"advancedDepth": false, "export": true, "copilotMessages": 30}'::jsonb
)
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO instruments (symbol, name, exchange, type, sector, industry) VALUES
  ('AAPL', 'Apple Inc.', 'NASDAQ', 'Stock', 'Technology', 'Consumer Electronics'),
  ('MSFT', 'Microsoft Corporation', 'NASDAQ', 'Stock', 'Technology', 'Software'),
  ('NVDA', 'NVIDIA Corporation', 'NASDAQ', 'Stock', 'Technology', 'Semiconductors'),
  ('SPY', 'SPDR S&P 500 ETF Trust', 'NYSE Arca', 'ETF', 'Broad Market', 'Large Blend'),
  ('QQQ', 'Invesco QQQ Trust', 'NASDAQ', 'ETF', 'Broad Market', 'Large Growth'),
  ('JPM', 'JPMorgan Chase & Co.', 'NYSE', 'Stock', 'Financials', 'Diversified Banks'),
  ('XOM', 'Exxon Mobil Corporation', 'NYSE', 'Stock', 'Energy', 'Integrated Oil & Gas'),
  ('UNH', 'UnitedHealth Group Inc.', 'NYSE', 'Stock', 'Health Care', 'Managed Health Care')
ON CONFLICT (symbol) DO NOTHING;

INSERT INTO watchlists (id, user_id, name)
VALUES ('00000000-0000-4000-8000-000000000010', '00000000-0000-4000-8000-000000000001', 'Default')
ON CONFLICT (user_id, name) DO NOTHING;

INSERT INTO watchlist_items (watchlist_id, instrument_id, position)
SELECT '00000000-0000-4000-8000-000000000010', id,
       CASE symbol WHEN 'AAPL' THEN 0 WHEN 'NVDA' THEN 1 WHEN 'SPY' THEN 2 ELSE 3 END
FROM instruments
WHERE symbol IN ('AAPL', 'NVDA', 'SPY', 'JPM')
ON CONFLICT DO NOTHING;

COMMIT;
