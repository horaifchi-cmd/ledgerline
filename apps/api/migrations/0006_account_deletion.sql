-- Account deletion.
--
-- The credit ledger stays append-only, with one narrow exception: when a report
-- is deleted, its ledger line may lose the pointer to it. Nothing else about a
-- line can change, and lines still cannot be deleted.
CREATE OR REPLACE FUNCTION reject_ledger_mutation() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'UPDATE'
     AND OLD.analysis_id IS NOT NULL
     AND NEW.analysis_id IS NULL
     AND to_jsonb(NEW) - 'analysis_id' = to_jsonb(OLD) - 'analysis_id' THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'usage_ledger is append-only; insert a correcting line instead';
END;
$$;

-- So that deleting and re-registering cannot reset a month's free credits: a
-- keyed fingerprint of the address and the credits used, kept for that month only.
CREATE TABLE IF NOT EXISTS deleted_accounts (
  email_hash bytea PRIMARY KEY,
  month text NOT NULL,
  credits_used integer NOT NULL CHECK (credits_used >= 0),
  deleted_at timestamptz NOT NULL DEFAULT now()
);
