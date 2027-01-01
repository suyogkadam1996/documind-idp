# ADR 0010: A public demo on one small free server

**Status:** accepted · **Date:** 2027-01-01

## Context

Anybody should be able to try DocuMind with a link, without an installation and without costs for us. The
demo needs the web app, the AI gateway, the text recogniser and a database. Visitors must not see or
disturb each other, and nobody should be led to show a real invoice or ID card to a demo.

## Decision

1. Streamlit Community Cloud runs the web app, Neon the database. The web app starts Sentinel itself, as a
   second program that can only be reached on the same computer, in one exact version.
2. **Every visit gets its own set of tables** (a PostgreSQL schema). Only the connection knows which visitor
   it belongs to. All other code is the same as on the command line, so no query can forget to ask for the
   visitor, and an invoice booked by one visitor is not "already booked" for the next one. Visits are
   deleted after a day, at the next start of the app.
3. **Only our own examples, no uploads.** So no real document can reach the demo or an AI company.
4. The page has no rules of its own. Approve, reject and correct are the functions of `documind/inbox.py`.
5. One document is read at a time, because the text recogniser needs several hundred MB for a moment. After
   each document, the memory is given back.
6. A visit can have 15 documents read with the AI. ID cards don't count: they need no AI.
7. Pictures of ID cards are never kept in the page's memory, so they are really gone after the decision.

## Consequences

- In our measurement, the web app needed about 450 MB at rest and 1.0 GB for a moment, Sentinel about
  90 MB more.
- The first start after a long sleep takes a minute or two.
- The mailbox in the cloud ([ADR 0009](0009-cloud-mailbox.md)) is not part of the demo. There, a button lets
  the document arrive.
- Separate schemas protect visitors from each other's data, but it is one database user. For several real
  customers, each would need their own user or database.
