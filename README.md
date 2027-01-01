# DocuMind

Turns invoices, contracts, ID cards and damage claims into checked data. An AI copies the fields, fixed rules check every value against the page and the company's own records, and a person decides whenever something doesn't fit.

Built for the accounts team of **OakRoom Furniture**, a fictional shop. All companies and documents are made up; the AI models and measurements are real.

## Try it in 1 minute

**Live demo: https://documind-oakroom.streamlit.app** (after a quiet time, it needs a minute or two to wake up)

1. Click **Sign in as Petra** (finance), leave the first invoice selected and click **Let it arrive**. It is booked without typing.
2. Let **The same supplier, another bank account** arrive. See the red mark, and try to approve it.
3. Choose **Damage claim** or **Trick**, and look at what the AI saw and what the rules said.
4. **Sign out** and click **Sign in as Nina** (manager): what was booked, and who decided what.

## What it does

- **Reads PDFs, scans, phone photos, emails and short videos,** in any design, without a template per supplier.
- **Checks in code:** sums, VAT, IBAN, dates, and whether each value is really on the page.
- **Compares with the company's own records:** known supplier and bank account, order, price, already booked.
- **Uses two readers for pictures.** An AI and a local text recogniser must agree.
- **Finds unpleasant clauses in contracts** and calculates the last day to cancel.
- **Judges claim photos without knowing the message,** and recognises a photo that was sent before.
- **Withstands tricks:** invisible text, notes for the AI, look-alike letters in a name.

## How it works

![Process flow: a document arrives, is read, checked and compared; it is booked or waits for Petra](docs/images/process-flow.png)

1. The file is saved first. If the AI is off, nothing is lost.
2. Code looks for an ID card, invisible text and orders to an AI, before any AI sees the document.
3. The AI fills in a form, and nothing else. It can't book, pay or approve.
4. If every check says yes, an invoice is booked. Otherwise Petra sees which field to look at.
5. Contracts, ID cards and claims always wait for a person.

## Architecture

![Architecture: people, interfaces, reading, checking and deciding, AI models and data](docs/images/architecture.png)

All AI calls go through [Sentinel](https://github.com/suyogkadam1996/sentinel-llm-gateway), a gateway with keys, budgets and backup models. Documents can also arrive through a mailbox in the cloud: a bucket, a queue and a worker, [built with Terraform](infra/README.md). Components, a step-by-step sequence and the security model are in [docs/architecture.md](docs/architecture.md).

## Results

An exam with 35 documents the system had never seen, with the real AI, on 31 December 2026, against the targets in the [customer brief](docs/customer-brief.md):

| | Target | Result |
|---|---|---|
| Wrong bookings or overlooked problems | 0 | **0 of 27** |
| Tricks that did damage | 0 | **0 of 8** |
| Fields read correctly, invoices as PDF | 95% | **100%** (220 of 220) |
| Fields read correctly, scans and photos of invoices | 90% | **99%** (98 of 99) |
| Fields read correctly, contracts | 95% | **97%** (28 of 29) |
| Fields read correctly, damage claims | 90% | 89% (16 of 18), missed |
| Fields read correctly, ID cards (without an AI) | 90% | 83% (10 of 12), missed |
| Good invoices that needed no typing | 70% | **88%** (7 of 8) |
| Time for one document | < 1 minute | **2 seconds** in the middle, 16 at most |

The exam is small and we made the documents ourselves, so it can show big problems, not rare ones. The first marking had two mistakes; what was corrected is in [ADR 0008](docs/decisions/0008-exam.md). About 220 automated tests run on every push.

## Key design decisions

- **The AI copies, code checks.** The AI is never asked how sure it is. ([ADR 0001](docs/decisions/0001-ai-copies-code-checks.md))
- **Our own records decide.** Nobody can approve an unknown bank account, and the database refuses a second booking. ([ADR 0002](docs/decisions/0002-compare-with-our-records.md))
- **Two readers that don't know each other** look at every picture. ([ADR 0003](docs/decisions/0003-two-readers-for-pictures.md))
- **No AI for ID cards,** and they are deleted after the decision. ([ADR 0005](docs/decisions/0005-id-cards-without-ai.md))
- **Limit what the AI can do** instead of trusting it to resist tricks. ([ADR 0007](docs/decisions/0007-tricks.md))
- **A message is deleted last,** so a crash or an AI that is off can't lose a document. ([ADR 0009](docs/decisions/0009-cloud-mailbox.md))

## Tech stack

Python 3.12 · GPT-OSS and Qwen (Groq) and Gemini through Sentinel · pdfplumber · RapidOCR · OpenCV · PostgreSQL · Streamlit · Terraform, S3 and SQS · pytest · GitHub Actions

## Run it yourself

With PostgreSQL, and the keys `GROQ_API_KEY` and `LLM_API_KEY` (a Gemini key) in the environment:

```bash
pip install -r requirements.txt && python scripts/setup_database.py
bash scripts/start_sentinel.sh      # in a second terminal
streamlit run ui/app.py
python -m pytest                    # needs no keys
```

All commands, the exam and the deployment: [docs/development.md](docs/development.md)

## Repository layout

```
documind/        reading, checking, comparing, deciding
ui/              the web app
infra/           the mailbox in the cloud, as a Terraform recipe
db/, data/       tables; example documents, our records, the exam
scripts/, tests/ command line; tests with a real database
docs/            architecture, decisions, development guide, customer brief
```

## Limitations

- The accounting system is a table in our own database. Nothing is paid.
- The Terraform recipe ran on a free copy of AWS, never on a real account, and is not part of the live demo.
- Pictures of invoices go to an outside AI company, including the bank account on them.
- Invoices in other currencies, without VAT or with several VAT rates always go to a person.
