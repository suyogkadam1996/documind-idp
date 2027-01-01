-- Only for the web app. Safe to run again.

-- People who may sign in.
CREATE TABLE IF NOT EXISTS users (
    email         text PRIMARY KEY,
    name          text NOT NULL,
    role          text NOT NULL CHECK (role IN ('finance', 'manager')),
    password_hash text NOT NULL
);

-- In the public demo, every visit has its own set of tables (a PostgreSQL "schema").
CREATE TABLE IF NOT EXISTS visits (
    name       text PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT now()
);
