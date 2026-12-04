-- A 6-digit code sent beside each sign-in link, with a cap on wrong guesses.
ALTER TABLE login_tokens ADD COLUMN IF NOT EXISTS code_hash bytea;
ALTER TABLE login_tokens ADD COLUMN IF NOT EXISTS attempts integer NOT NULL DEFAULT 0;
