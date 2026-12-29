-- More kinds of documents. Safe to run again.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema()
               AND table_name = 'documents' AND column_name = 'invoice') THEN
        ALTER TABLE documents RENAME COLUMN invoice TO form;   -- now also contracts and ID cards
    END IF;
END $$;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS kind text CHECK (kind IN ('invoice', 'contract', 'id card'));
UPDATE documents SET kind = 'invoice' WHERE kind IS NULL AND form IS NOT NULL;
ALTER TABLE documents ALTER COLUMN file DROP NOT NULL;         -- ID cards are deleted after the decision
ALTER TABLE documents DROP CONSTRAINT IF EXISTS documents_status_check;
ALTER TABLE documents ADD CONSTRAINT documents_status_check
    CHECK (status IN ('new', 'waiting', 'booked', 'approved', 'rejected'));

-- What our company accepts in a contract without a special reason.
CREATE TABLE IF NOT EXISTS contract_rules (
    rule   text PRIMARY KEY,
    most   numeric NOT NULL
);

-- Approved contracts, with the dates nobody should forget.
CREATE TABLE IF NOT EXISTS contracts (
    document_id    integer PRIMARY KEY REFERENCES documents,
    provider       text NOT NULL,
    monthly_price  numeric(12, 2) NOT NULL,
    starts         date NOT NULL,
    ends           date NOT NULL,
    cancel_by      date NOT NULL,   -- the last day on which we can cancel
    renewal        text             -- what happens if we don't, for example "12 months"
);

-- People who want to buy on account for their company. We check who they are.
CREATE TABLE IF NOT EXISTS applicants (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        text NOT NULL,
    birth_date  date NOT NULL,
    company     text NOT NULL,
    UNIQUE (name, birth_date)
);

-- The result of an ID check. Only this stays: no picture, no document number.
CREATE TABLE IF NOT EXISTS id_checks (
    document_id   integer PRIMARY KEY REFERENCES documents,
    applicant_id  integer NOT NULL REFERENCES applicants,
    valid_until   date NOT NULL,
    checked_by    text NOT NULL,
    checked_at    timestamptz NOT NULL DEFAULT now()
);
