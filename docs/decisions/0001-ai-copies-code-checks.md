# ADR 0001: The AI copies, code converts and checks

**Status:** accepted · **Date:** 2026-12-29

## Context

Every supplier designs its invoices differently. Ways to read them:

- **A template per supplier** ("the total is always here"). Exact and free, but each new supplier
  and each new design needs work.
- **An AI that returns finished data.** Handles any design. But if it reads 1.310,00 as 1.31, or
  "corrects" a wrong sum, nobody notices.
- **An AI that only copies, and code that checks.** Handles any design, and most mistakes show up,
  because the numbers of an invoice must fit together.

## Decision

1. If the PDF has text inside, we take exactly that text. No AI reads letters that we already have.
   (Scans and photos: [ADR 0003](0003-two-readers-for-pictures.md).)
2. The AI fills in a fixed form by copying what is printed. It never calculates or corrects.
3. Code looks up every copied value on the page. What isn't there was made up or changed.
4. Code turns text into numbers and dates. If it can mean two things ("03/04/2027"), a person decides.
5. Code checks the sums, the IBAN's checksum, the dates, and that the invoice is for us.
6. An invoice is ready only if every check says yes. "Could not check" is not a yes.
7. We don't ask the AI to say how sure it is. A model can be sure and wrong, and the checks are
   facts.

## Consequences

**Good**
- In the tests, every single changed digit in an amount is found.
- Mistakes of the supplier are found by the same rules as mistakes of the AI.
- A person sees which field is the problem, not only "error".

**Trade-offs**
- Names, order numbers and due dates don't take part in any sum. A wrong one that is printed
  somewhere on the page passes. Comparing with our own records will close part of this gap.
- If no due date or order number is found, the invoice still counts as ready.
- The IBAN's checksum finds typing mistakes, not a wrong account owner.
- Invoices without VAT, in other currencies or with several VAT rates always go to a person.

## When to change our mind

If one supplier sends most of the invoices, a template for that supplier is cheaper. If suppliers
send electronic invoices (XML), read those directly: then no AI is needed.
