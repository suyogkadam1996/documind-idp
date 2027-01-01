# Architecture

![Architecture: people, interfaces, reading, checking and deciding, AI models and data](images/architecture.png)

The way of a document, from arrival to the decision, is in the [process flow](images/process-flow.png).

## Components

| File | Job |
|---|---|
| `documind/inbox.py` | The desk: a document arrives, waits, is corrected, approved, rejected or booked |
| `documind/kinds.py` | Finds out what kind of document it is, and knows what happens with each kind |
| `documind/reading.py`, `pdf.py`, `pictures.py` | Get the text out: from the file, or with the text recogniser |
| `documind/tricks.py` | Finds invisible text and orders to an AI |
| `documind/invoice.py`, `contract.py`, `claim.py`, `id_card.py` | One form per kind, the question to the AI, and the checks |
| `documind/checks.py`, `values.py` | Reads amounts and dates strictly; sums, IBAN, dates |
| `documind/records.py` | Compares with our own records; writes the booking |
| `documind/mail.py`, `video.py`, `fingerprint.py` | Claims: emails, the best pictures of a video, pictures we have seen before |
| `documind/ai.py` | The only place that talks to an AI, through Sentinel. Checks every answer's shape |
| `documind/cloud.py`, `infra/` | The mailbox in the cloud (S3, SQS) and its Terraform recipe |
| `documind/exam.py` | Gives marks for 35 unseen documents |
| `documind/demo.py`, `gateway.py`, `users.py` | Only for the web app: a desk per visitor, starting Sentinel, sign-in |
| `ui/app.py`, `ui/paper.py` | The web app, and the document with its marks |

## One scanned invoice

```mermaid
sequenceDiagram
    participant B as Bucket and queue
    participant I as inbox.py
    participant R as Text recogniser (local)
    participant S as Sentinel (AI)
    participant D as PostgreSQL
    participant P as Petra
    B->>I: a file has arrived
    I->>D: save the file (fingerprint: already known?)
    I->>R: read the picture
    R-->>I: lines of text
    I->>I: is it an ID card? does it speak to an AI?
    I->>S: picture + empty form
    S-->>I: fields, copied as printed
    I->>I: did the text recogniser see the same values?
    I->>I: sums, IBAN, dates
    I->>D: supplier, bank account, order, booked before?
    alt every check says yes
        I->>D: book it, once
    else one check says no
        I->>D: waiting, with the fields to look at
        P->>I: correct, approve with a reason, or reject
        I->>D: check again, then book or reject
    end
    I->>B: done: delete the file, then the message
```

## What happens with each kind

| Kind | Who reads | Booked without a person? | After the decision |
|---|---|---|---|
| Invoice, PDF | AI; code finds every value on the page | Yes, if all 16 checks say yes | One row in the accounting system |
| Invoice, scan or photo | AI, and the text recogniser as second reader | Yes, if both agree and all checks say yes | The same |
| Contract | AI copies each term with its sentence | Never | Last day to cancel |
| ID card | Text recogniser only, no AI | Never | Picture and data are deleted |
| Damage claim | AI judges the pictures without knowing the message | Never | Refund, from our own price |

## Status of a document

| Status | Meaning | What can follow |
|---|---|---|
| new | Saved, but not read yet, for example because the AI is off | waiting, booked |
| waiting | A person must decide | booked, approved, rejected |
| booked | In the accounting system | – |
| approved | A contract, ID card or claim was accepted | – |
| rejected | Not accepted | – |

## Security model

| Danger | Protection |
|---|---|
| The AI misreads or invents a value | The value must be on the page (PDF), or the second reader must see it too |
| A changed bank account | Only the account in our supplier list counts. Nobody can approve another one |
| The same invoice twice | `UNIQUE` on supplier and invoice number in the database |
| A document gives orders to the AI | Invisible text and orders to an AI stop the document. And the AI can only fill in a form: it can't book, pay or approve |
| A claim influences how its photos are judged | The AI that sees the photos never sees the message |
| An ID card reaches an AI company | Recognised by code before any AI is asked; also when it is attached to an email |
| A real ID card is kept | Only example cards are accepted; everything else is not saved |
| A crash in the middle | File and message are deleted last. Handling twice is harmless, because the file's fingerprint is known |
| A worker in the cloud is taken over | It may only use one folder, one queue and one key |
| A visitor of the demo sees others' data | Every visit has its own tables |

Known gap: bank account numbers on **pictures** do reach the AI company. In text, Sentinel hides them.

## Data

| Table | Holds |
|---|---|
| `suppliers`, `orders`, `sales_orders`, `contract_rules`, `applicants` | What we know before a document arrives |
| `documents` | The file, its fingerprint, the copied fields, the checks, the status |
| `decisions` | Who did what, when and why |
| `bookings`, `contracts`, `claims`, `id_checks` | Results |
| `users`, `visits` | Only the web app: sign-in (scrypt), and one schema per visit |

## Decisions

| # | Decision |
|---|---|
| [0001](decisions/0001-ai-copies-code-checks.md) | The AI copies, code checks |
| [0002](decisions/0002-compare-with-our-records.md) | Our own records decide; an invoice is booked once |
| [0003](decisions/0003-two-readers-for-pictures.md) | Two readers for scans and photos |
| [0004](decisions/0004-contracts.md) | Contracts: value and sentence, and words that must not be overlooked |
| [0005](decisions/0005-id-cards-without-ai.md) | ID cards without an AI, deleted after the decision |
| [0006](decisions/0006-damage-claims.md) | Claims: pictures are judged without the message |
| [0007](decisions/0007-tricks.md) | Invisible text, and orders to an AI |
| [0008](decisions/0008-exam.md) | An exam with unseen documents |
| [0009](decisions/0009-cloud-mailbox.md) | A mailbox in the cloud, built with Terraform |
| [0010](decisions/0010-web-app.md) | A public demo on one small free server |

## Known limits

- Order lines are not compared with the ordered articles, only the net total. Part deliveries always wait.
- Names, order numbers and due dates are only checked for "is it on the page".
- The text recogniser sometimes loses a gap or mixes up "T" and "I". Then a person looks.
- Other currencies, no VAT, or several VAT rates on one invoice always go to a person.
- The Terraform recipe ran on a free copy of AWS, never on a real account. The worker's computer and the
  database are not part of it.
