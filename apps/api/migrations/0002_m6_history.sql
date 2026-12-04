-- M6 history and notes.
-- Soft-deleted analyses remain readable through explicit restore routes and are
-- hidden from default history and detail reads. Titles are user-authored labels;
-- the instrument name stays immutable reference data.

BEGIN;

ALTER TABLE analyses ADD COLUMN IF NOT EXISTS title text;
ALTER TABLE analyses ADD COLUMN IF NOT EXISTS updated_at timestamptz;
ALTER TABLE analyses ADD COLUMN IF NOT EXISTS deleted_at timestamptz;

UPDATE analyses SET updated_at = created_at WHERE updated_at IS NULL;

ALTER TABLE analyses ALTER COLUMN updated_at SET DEFAULT now();
ALTER TABLE analyses ALTER COLUMN updated_at SET NOT NULL;

CREATE INDEX IF NOT EXISTS analyses_user_updated_idx
ON analyses (user_id, updated_at DESC)
WHERE deleted_at IS NULL;

CREATE INDEX IF NOT EXISTS analyses_user_deleted_idx
ON analyses (user_id, deleted_at DESC)
WHERE deleted_at IS NOT NULL;

COMMIT;
