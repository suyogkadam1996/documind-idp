# ADR 0009: A mailbox in the cloud, built with Terraform

**Status:** accepted · **Date:** 2026-12-31

## Context

So far, somebody types a command to add a document. In a company, documents arrive at any time, many at
once, also while the AI is off or the program is being updated. Nothing may get lost, and nothing may be
booked twice.

## Decision

1. **A bucket and a queue.** A file arrives in the bucket (S3), the cloud writes a message into the queue
   (SQS), and a worker takes one message after the other. The arrival and the work are separate, so a busy
   or stopped worker is no problem.
2. **A message is deleted last,** after the document is saved in our database. If the worker stops in the
   middle, the message comes back. A document can be handled twice, which is harmless, because the
   database knows the file by its fingerprint.
3. **Three attempts, then the queue "failed"** and an alarm. A broken message can't block the others, and
   after the repair it can be tried again.
4. **The bucket is a mailbox, not an archive.** The worker deletes each file after saving it. This also
   keeps the promise to delete ID cards. After 14 days, the cloud deletes what was forgotten.
5. **The worker may do only what it needs:** read and delete files in one folder, use one queue, read one
   key. If somebody takes it over, the rest of the account is safe.
6. **Everything is written in Terraform.** The keys are not: the recipe only builds the empty safe.
7. **Tested on a free copy of AWS** (Floci) instead of a real account, because this project must not cost
   anything.

## Consequences

**Good**
- The same recipe builds a test and a live system, and every change can be seen in Git.
- More documents need only more workers.

**Trade-offs**
- A copy of AWS is not AWS. Permissions, limits and costs are not really tested, and the recipe has never
  run on a real account.
- The computer for the worker and the database are missing. For AWS, the plan would be ECS Fargate for
  the worker and RDS for PostgreSQL.
- If the AI is off for longer than about half a minute, documents land in "failed" and somebody must
  start them again (`scripts/cloud.py retry-failed`).
- Two workers could read the same file at the same moment and use two AI calls. It is still booked once.

## When to change our mind

With a few documents a day, a simple folder that is checked every minute would be enough.
