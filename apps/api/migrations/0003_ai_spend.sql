-- Stage A: one row per billed model completion, used by the monthly spend guard.
-- Rows survive analysis deletion: money spent stays spent.
CREATE TABLE IF NOT EXISTS ai_spend (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  provider text NOT NULL,
  model text NOT NULL,
  input_tokens integer CHECK (input_tokens >= 0),
  output_tokens integer CHECK (output_tokens >= 0),
  cost_usd numeric(14, 6) NOT NULL CHECK (cost_usd >= 0),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ai_spend_created_idx ON ai_spend (created_at);
