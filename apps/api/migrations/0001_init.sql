-- Ledgerline initial schema, PostgreSQL 16.
-- M1 delivers the schema and migration path; the runnable shell reads fixtures.
-- Apply with: psql "$DATABASE_URL" -f migrations/0001_init.sql

BEGIN;

CREATE TABLE IF NOT EXISTS users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text NOT NULL,
  name text,
  email_verified_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  deleted_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS users_email_lower_uidx ON users (lower(email));

CREATE TABLE IF NOT EXISTS profiles (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  timezone text NOT NULL DEFAULT 'America/New_York',
  default_timeframe text NOT NULL DEFAULT '1D'
    CHECK (default_timeframe IN ('1D', '4H', '1H', '30m', '15m')),
  default_depth text NOT NULL DEFAULT 'deep'
    CHECK (default_depth IN ('basic', 'deep', 'advanced')),
  risk_per_trade numeric(14, 2) CHECK (risk_per_trade IS NULL OR risk_per_trade > 0),
  max_position_pct numeric(5, 2) NOT NULL DEFAULT 10
    CHECK (max_position_pct > 0 AND max_position_pct <= 100),
  onboarding_completed_at timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash bytea NOT NULL UNIQUE,
  user_agent text,
  ip inet,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz
);
CREATE INDEX IF NOT EXISTS sessions_user_idx ON sessions (user_id, expires_at DESC);

CREATE TABLE IF NOT EXISTS subscriptions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  stripe_customer_id text UNIQUE,
  stripe_subscription_id text UNIQUE,
  plan text NOT NULL CHECK (plan IN ('free', 'pro', 'elite')),
  status text NOT NULL CHECK (status IN (
    'trialing', 'active', 'past_due', 'canceled', 'unpaid',
    'incomplete', 'incomplete_expired', 'paused'
  )),
  current_period_start timestamptz,
  current_period_end timestamptz,
  cancel_at_period_end boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS subscriptions_user_idx ON subscriptions (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS entitlements (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  plan text NOT NULL CHECK (plan IN ('free', 'pro', 'elite')),
  credits_per_period integer NOT NULL CHECK (credits_per_period >= 0),
  max_watchlist integer NOT NULL CHECK (max_watchlist >= 0),
  history_months integer NOT NULL CHECK (history_months >= 0),
  features jsonb NOT NULL DEFAULT '{}'::jsonb,
  valid_from timestamptz NOT NULL DEFAULT now(),
  valid_until timestamptz,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS instruments (
  id bigserial PRIMARY KEY,
  symbol text NOT NULL UNIQUE,
  name text NOT NULL,
  exchange text NOT NULL,
  type text NOT NULL CHECK (type IN ('Stock', 'ETF')),
  sector text,
  industry text,
  currency text NOT NULL DEFAULT 'USD',
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS bars (
  instrument_id bigint NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
  timeframe text NOT NULL CHECK (timeframe IN ('1D', '4H', '1H', '30m', '15m')),
  ts timestamptz NOT NULL,
  open numeric(18, 6) NOT NULL,
  high numeric(18, 6) NOT NULL,
  low numeric(18, 6) NOT NULL,
  close numeric(18, 6) NOT NULL,
  volume bigint NOT NULL CHECK (volume >= 0),
  source text NOT NULL,
  adjusted boolean NOT NULL DEFAULT false,
  ingested_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (instrument_id, timeframe, ts),
  CHECK (high >= low AND high >= open AND high >= close AND low <= open AND low <= close)
);
CREATE INDEX IF NOT EXISTS bars_recent_idx ON bars (instrument_id, timeframe, ts DESC);

CREATE TABLE IF NOT EXISTS analyses (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  instrument_id bigint NOT NULL REFERENCES instruments(id),
  depth text NOT NULL CHECK (depth IN ('basic', 'deep', 'advanced')),
  timeframe text NOT NULL,
  status text NOT NULL DEFAULT 'queued'
    CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'canceled')),
  data_as_of timestamptz,
  idempotency_key text,
  error_code text,
  created_at timestamptz NOT NULL DEFAULT now(),
  started_at timestamptz,
  finished_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS analyses_idempotency_uidx
  ON analyses (user_id, idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS analyses_user_idx ON analyses (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS analyses_instrument_idx ON analyses (instrument_id, created_at DESC);

CREATE TABLE IF NOT EXISTS analysis_versions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_id uuid NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
  version integer NOT NULL CHECK (version > 0),
  fact_bundle jsonb NOT NULL,
  report jsonb,
  report_schema_version text,
  engine_version text NOT NULL,
  prompt_version text,
  model text,
  input_hash text NOT NULL,
  output_hash text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (analysis_id, version)
);

CREATE TABLE IF NOT EXISTS analysis_sections (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_version_id uuid NOT NULL REFERENCES analysis_versions(id) ON DELETE CASCADE,
  key text NOT NULL,
  title text NOT NULL,
  body text NOT NULL,
  ordinal integer NOT NULL CHECK (ordinal >= 0),
  evidence_ids text[] NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (analysis_version_id, key)
);

CREATE TABLE IF NOT EXISTS analysis_evidence (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  analysis_version_id uuid NOT NULL REFERENCES analysis_versions(id) ON DELETE CASCADE,
  evidence_id text NOT NULL,
  kind text NOT NULL,
  payload jsonb NOT NULL,
  source_ref text,
  as_of timestamptz,
  UNIQUE (analysis_version_id, evidence_id)
);

CREATE TABLE IF NOT EXISTS notes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  analysis_version_id uuid REFERENCES analysis_versions(id) ON DELETE SET NULL,
  body text NOT NULL CHECK (length(body) BETWEEN 1 AND 20000),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS notes_user_idx ON notes (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS chat_threads (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  analysis_id uuid REFERENCES analyses(id) ON DELETE CASCADE,
  title text,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chat_messages (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  thread_id uuid NOT NULL REFERENCES chat_threads(id) ON DELETE CASCADE,
  role text NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
  body text NOT NULL,
  evidence_ids text[] NOT NULL DEFAULT '{}',
  model text,
  credits_charged integer NOT NULL DEFAULT 0 CHECK (credits_charged >= 0),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS chat_messages_thread_idx ON chat_messages (thread_id, created_at);

CREATE TABLE IF NOT EXISTS watchlists (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name text NOT NULL DEFAULT 'Default',
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, name)
);

CREATE TABLE IF NOT EXISTS watchlist_items (
  watchlist_id uuid NOT NULL REFERENCES watchlists(id) ON DELETE CASCADE,
  instrument_id bigint NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
  position integer NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (watchlist_id, instrument_id)
);

-- Append-only usage ledger. Balance is a SQL aggregate, never a mutable column.
CREATE TABLE IF NOT EXISTS usage_ledger (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  analysis_id uuid REFERENCES analyses(id) ON DELETE SET NULL,
  kind text NOT NULL CHECK (kind IN ('grant', 'consume', 'release', 'refund', 'adjustment')),
  credits_delta integer NOT NULL CHECK (credits_delta <> 0),
  status text NOT NULL DEFAULT 'committed'
    CHECK (status IN ('committed', 'released', 'refunded', 'adjusted')),
  idempotency_key text NOT NULL UNIQUE,
  stripe_event_id text,
  memo text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS usage_ledger_user_idx ON usage_ledger (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS usage_reservations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  idempotency_key text NOT NULL UNIQUE,
  credits integer NOT NULL CHECK (credits > 0),
  status text NOT NULL DEFAULT 'reserved'
    CHECK (status IN ('reserved', 'committed', 'released', 'expired')),
  expires_at timestamptz NOT NULL,
  committed_ledger_id uuid REFERENCES usage_ledger(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  resolved_at timestamptz
);
CREATE INDEX IF NOT EXISTS usage_reservations_open_idx
  ON usage_reservations (user_id, expires_at) WHERE status = 'reserved';

CREATE TABLE IF NOT EXISTS audit_logs (
  id bigserial PRIMARY KEY,
  actor_user_id uuid REFERENCES users(id) ON DELETE SET NULL,
  action text NOT NULL,
  target_type text,
  target_id text,
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  ip inet,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_logs_created_idx ON audit_logs (created_at DESC);

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS users_updated_at ON users;
CREATE TRIGGER users_updated_at BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS profiles_updated_at ON profiles;
CREATE TRIGGER profiles_updated_at BEFORE UPDATE ON profiles
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS subscriptions_updated_at ON subscriptions;
CREATE TRIGGER subscriptions_updated_at BEFORE UPDATE ON subscriptions
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS notes_updated_at ON notes;
CREATE TRIGGER notes_updated_at BEFORE UPDATE ON notes
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();
DROP TRIGGER IF EXISTS chat_threads_updated_at ON chat_threads;
CREATE TRIGGER chat_threads_updated_at BEFORE UPDATE ON chat_threads
  FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE OR REPLACE FUNCTION reject_ledger_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'usage_ledger is append-only; insert a correcting line instead';
END;
$$;

DROP TRIGGER IF EXISTS usage_ledger_immutable ON usage_ledger;
CREATE TRIGGER usage_ledger_immutable BEFORE UPDATE OR DELETE ON usage_ledger
  FOR EACH ROW EXECUTE FUNCTION reject_ledger_mutation();

COMMIT;
