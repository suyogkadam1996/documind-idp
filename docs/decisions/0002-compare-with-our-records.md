# ADR 0002: Our own records decide, and an invoice is booked once

**Status:** accepted · **Date:** 2026-12-29

## Context

An invoice can be perfect on paper and still be wrong. The three expensive cases:

- **A changed bank account.** A thief sends a real-looking invoice with another IBAN. The checksum
  fits, because it is a real account.
- **The same invoice twice,** for example once as an invoice and once as a reminder.
- **Something we never ordered,** or at another price.

Nothing on the page shows this. Only a comparison with what we already know does.

## Decision

1. Every invoice is compared with our supplier list, our orders and the earlier bookings.
2. If all checks say yes, it is booked without a person. Booking is not paying: the payment itself
   is not part of this system.
3. Otherwise it waits. A person can:
   - **correct** a field the AI misread. The new value must be printed on the page too, so nobody
     can quietly change what the supplier wrote;
   - **approve** it with a reason, but only if the open question is about the order (no order,
     another amount, a second invoice for the same order);
   - **reject** it with a reason.
4. Wrong sums, an unknown supplier, another bank account or a double invoice can't be approved. A new
   bank account must first be changed in the supplier list, after a call to a number we already had.
5. The supplier's name must be exactly the one in our list. "Almost the same" is a typical trick.
6. The database refuses a second booking with the same supplier and invoice number. This holds even
   if two people approve at the same moment.
7. The file is saved before anything reads it, and every decision is written down with name and reason.

## Consequences

**Good**
- Neither the AI nor a tired person can send money to a new account through this system.
- If the AI is off, no document is lost.

**Trade-offs**
- Suppliers that write their name in several ways wait for a person until the list is updated.
- Part deliveries and part invoices always wait, because the amount differs from the order.
- The lines are not compared with the ordered articles, only the total.
- An invoice number that the AI misreads could hide a double invoice. The check "the order has no
  other invoice" is the second net for this.

## When to change our mind

If many good invoices wait only because of small price differences, allow a small tolerance, chosen by
the finance team.
