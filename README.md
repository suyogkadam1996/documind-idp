# DocuMind

Turns documents into checked data. An AI copies the fields from an invoice, fixed rules check every
value, and a person looks at everything that doesn't fit.

Built for the accounts team of **OakRoom Furniture**, a fictional shop. All companies and documents
are made up.

> In development. Working today: invoices as PDF files with text inside.

## Run it

```bash
pip install -r requirements.txt
python -m pytest                                           # no key needed
bash scripts/start_sentinel.sh                             # the AI gateway; leave it running
python scripts/read_invoice.py data/invoices/brettner.pdf  # in a second terminal
```

## Read more

- [Customer brief](docs/customer-brief.md): the problem and how success is measured
- [ADR 0001](docs/decisions/0001-ai-copies-code-checks.md): the AI copies, code checks
