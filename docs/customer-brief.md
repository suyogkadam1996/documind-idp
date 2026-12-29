# Customer brief: documents at OakRoom Furniture

OakRoom Furniture is a fictional shop that sells furniture to hotels, cafés and offices. All data
in this project is made up.

## The customer

Petra works in finance. Suppliers send her invoices: chairs, lamps, fabrics, cleaning supplies.
Every one looks different. She types the numbers into the accounting system, and later pays them.
Other documents land on her desk too: contracts, ID documents of new business customers, and
damage claims with photos or short videos.

## The problem

1. **It is slow.** Open the file, find the fields, type them, compare the sums.
2. **Mistakes cost money.** A wrong digit in an amount or a bank account number means that money
   goes to the wrong place.
3. **Nobody has time to check everything.** Wrong sums, double invoices and changed bank accounts
   are easy to miss.
4. **Every supplier has its own design,** so a fixed template for each one doesn't work for long.

## What they asked for

The system reads the documents and fills in the fields. What is certainly right goes on without
typing. What isn't goes to Petra, with a mark on exactly the field she must look at.

## How we measure success

| Goal | Target |
|---|---|
| Wrong amounts or bank accounts that reach the accounting system | 0 |
| Invoices booked twice | 0 |
| Fields read correctly, PDF files with text | at least 95% |
| Fields read correctly, scans and photos | at least 90% |
| Good invoices that need no typing | at least 70% |
| Time per document | under 1 minute |

A document that goes to a person without need costs a minute. A wrong payment costs much more. So
in doubt, the system asks.

## Limits

- Free services only, and made-up documents only. Never real invoices or real ID documents.
- The accounting system is simulated by our own database.

## Not included

Making payments, tax advice, and proving that an ID document is genuine.
