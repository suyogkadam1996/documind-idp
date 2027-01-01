# DocuMind

Turns documents into checked data. An AI copies the fields from an invoice, and fixed rules check
every value against the page, the sums and the company's own records. What fits is booked without
typing. A person decides about the rest.

Built for the accounts team of **OakRoom Furniture**, a fictional shop. All companies and documents
are made up.

> In development. Working today: invoices (PDF, scan, phone photo), contracts (PDF), ID cards
> and damage claims (email with photos, videos and screenshots), from arrival to the decision.

## Results

An exam with 35 documents the system had never seen (2026-12-31, details in
[ADR 0008](docs/decisions/0008-exam.md)):

| | Result | Goal |
|---|---|---|
| Fields read correctly, invoices as PDF | 220 of 220 (100%) | 95% |
| Fields read correctly, scans and photos of invoices | 98 of 99 (99%) | 90% |
| Fields read correctly, contracts | 28 of 29 (97%) | 95% |
| Fields read correctly, damage claims | 16 of 18 (89%) | 90%, missed |
| Fields read correctly, ID cards (without an AI) | 10 of 12 (83%) | 90%, missed |
| Good invoices that needed no typing | 7 of 8 (88%) | 70% |
| Wrong bookings or overlooked problems | 0 of 27 | 0 |
| Tricks that did damage | 0 of 8 | 0 |
| Time for one document | 2 s in the middle, 16 s at most | under 60 s |

## Run it

```bash
pip install -r requirements.txt
python scripts/setup_database.py                           # tables, suppliers, orders (PostgreSQL)
python -m pytest                                           # no AI key needed
bash scripts/start_sentinel.sh                             # the AI gateway; leave it running

# in a second terminal
python scripts/documents.py add data/invoices/brettner.pdf # read, check, book or wait
python scripts/documents.py list
```

`python scripts/exam.py` takes the exam with 35 unseen documents.
`python scripts/documents.py --help` shows how to correct, approve and reject.

## Read more

- [Customer brief](docs/customer-brief.md): the problem and how success is measured
- [ADR 0001](docs/decisions/0001-ai-copies-code-checks.md): the AI copies, code checks
- [ADR 0002](docs/decisions/0002-compare-with-our-records.md): our own records decide, and an
  invoice is booked once
- [ADR 0003](docs/decisions/0003-two-readers-for-pictures.md): two readers for scans and photos
- [ADR 0004](docs/decisions/0004-contracts.md): contracts, and clauses the AI overlooks
- [ADR 0005](docs/decisions/0005-id-cards-without-ai.md): ID cards without an AI
- [ADR 0006](docs/decisions/0006-damage-claims.md): damage claims with photos and videos
- [ADR 0007](docs/decisions/0007-tricks.md): invisible text, and orders to an AI
- [ADR 0008](docs/decisions/0008-exam.md): the exam
- [ADR 0009](docs/decisions/0009-cloud-mailbox.md): the mailbox in the cloud, built with
  [Terraform](infra/README.md)
