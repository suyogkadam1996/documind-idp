-- Scans and photos have no letters inside. Two readers look at them, and a person can be the third.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS is_picture boolean NOT NULL DEFAULT false;
-- The fields a person has looked up on the picture, for example ["total"].
ALTER TABLE documents ADD COLUMN IF NOT EXISTS confirmed jsonb NOT NULL DEFAULT '[]';
