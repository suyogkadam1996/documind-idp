-- Damage claims. Safe to run again.
ALTER TABLE documents DROP CONSTRAINT IF EXISTS documents_kind_check;
ALTER TABLE documents ADD CONSTRAINT documents_kind_check
    CHECK (kind IN ('invoice', 'contract', 'id card', 'claim'));

-- What we delivered to our customers.
CREATE TABLE IF NOT EXISTS sales_orders (
    number      text PRIMARY KEY,
    customer    text NOT NULL,
    email       text NOT NULL,
    article     text NOT NULL,
    goods       text NOT NULL,              -- one word: chair, table, lamp
    quantity    integer NOT NULL CHECK (quantity > 0),
    unit_price  numeric(12, 2) NOT NULL     -- without VAT
);

-- Approved claims. A row means: this money goes back to the customer.
CREATE TABLE IF NOT EXISTS claims (
    document_id   integer PRIMARY KEY REFERENCES documents,
    order_number  text NOT NULL REFERENCES sales_orders,
    pieces        integer NOT NULL CHECK (pieces > 0),
    refund        numeric(12, 2) NOT NULL CHECK (refund > 0),
    approved_at   timestamptz NOT NULL DEFAULT now()
);
