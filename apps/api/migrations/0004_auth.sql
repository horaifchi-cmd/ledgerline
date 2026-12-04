-- Real sign-in: provider identity on users, and single-use magic-link tokens.
-- users already has email, email_verified_at, created_at and a unique index on
-- lower(email); this adds what is missing.
ALTER TABLE users ADD COLUMN IF NOT EXISTS auth_provider text
  CHECK (auth_provider IN ('google', 'email', 'demo'));
ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub text;
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_at timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS users_google_sub_uidx ON users (google_sub);

UPDATE users SET email = lower(email) WHERE email <> lower(email);
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_email_lowercase;
ALTER TABLE users ADD CONSTRAINT users_email_lowercase CHECK (email = lower(email));
UPDATE users SET auth_provider = 'demo' WHERE id = '00000000-0000-4000-8000-000000000001';

CREATE TABLE IF NOT EXISTS login_tokens (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  token_hash bytea NOT NULL UNIQUE,
  email text NOT NULL CHECK (email = lower(email)),
  expires_at timestamptz NOT NULL,
  used_at timestamptz,
  ip text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS login_tokens_email_idx ON login_tokens (email, created_at DESC);
CREATE INDEX IF NOT EXISTS login_tokens_ip_idx ON login_tokens (ip, created_at DESC);
CREATE INDEX IF NOT EXISTS login_tokens_created_idx ON login_tokens (created_at DESC);
