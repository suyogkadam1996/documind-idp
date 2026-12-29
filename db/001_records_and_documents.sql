-- Safe to run again: everything that already exists is skipped.

-- OUR OWN RECORDS: what we know before any invoice arrives.
CREATE TABLE IF NOT EXISTS suppliers (
    id    integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name  text NOT NULL UNIQUE,
    iban  text NOT NULL          -- the account we always pay to
);

CREATE TABLE IF NOT EXISTS orders (
    our_reference      text PRIMARY KEY,      -- ORDER-1003
    supplier_order_no  text UNIQUE,           -- B-70311, the supplier's own number for it
    supplier_id        integer NOT NULL REFERENCES suppliers,
    net_total          numeric(12, 2) NOT NULL CHECK (net_total > 0)
);

-- EVERY DOCUMENT THAT ARRIVED, with the file itself, so nothing gets lost.
CREATE TABLE IF NOT EXISTS documents (
    id           integer GENERATED ALWAYS AS IDENTITY (START WITH 2001) PRIMARY KEY,
    file_name    text NOT NULL,
    file         bytea NOT NULL,
    fingerprint  text NOT NULL UNIQUE,        -- the same file can only be added once
    status       text NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'waiting', 'booked', 'rejected')),
    page_text    text,
    invoice      jsonb,                       -- the fields, as copied from the page
    checks       jsonb NOT NULL DEFAULT '[]', -- the result of the last check
    problem      text,                        -- why there are no fields, for example "a scan"
    received_at  timestamptz NOT NULL DEFAULT now()
);

-- WHO DID WHAT. Rows are only added, never changed.
CREATE TABLE IF NOT EXISTS decisions (
    id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id  integer NOT NULL REFERENCES documents,
    who          text NOT NULL,
    action       text NOT NULL CHECK (action IN ('correct', 'approve', 'reject', 'book')),
    note         text NOT NULL,
    at           timestamptz NOT NULL DEFAULT now()
);

-- THE ACCOUNTING SYSTEM (simulated). A row here means: this invoice will be paid.
CREATE TABLE IF NOT EXISTS bookings (
    document_id     integer PRIMARY KEY REFERENCES documents,
    supplier_id     integer NOT NULL REFERENCES suppliers,
    invoice_number  text NOT NULL,            -- small letters, no spaces
    order_reference text REFERENCES orders,
    invoice_date    date NOT NULL,
    due_date        date,
    net_total       numeric(12, 2) NOT NULL,
    vat_amount      numeric(12, 2) NOT NULL,
    total           numeric(12, 2) NOT NULL CHECK (total = net_total + vat_amount),
    iban            text NOT NULL,
    booked_at       timestamptz NOT NULL DEFAULT now(),
    -- The last lock against paying twice. It holds even if two programs book at the same moment.
    UNIQUE (supplier_id, invoice_number)
);
