# ADR 0005: ID cards are checked without an AI, and deleted afterwards

**Status:** accepted · **Date:** 2026-12-29

## Context

New business customers who buy on account show an ID card. This is some of the most sensitive data a
company handles. Sending it to an AI company would need a contract, a reason and the person's consent.

Every ID card has three lines for machines at the bottom, with check digits, in a format that is the
same in most countries (ICAO 9303). They were made to be read without intelligence.

## Decision

1. ID cards are recognised by code before any AI is asked. The rule is cautious: words such as
   "identity card" are enough. If the lines can't be read, a person takes over, not an AI.
2. The text recogniser on our own computer reads the lines. Code checks the check digits, compares the
   lines with the printed side, and checks the date, the age, and that we expect this person.
3. Reading mistakes are repaired only where the standard leaves one possibility (a letter O can't stand
   in a date).
4. A person always decides, because code can't see if a card is genuine or if the photo fits. A failed
   check can't be overruled.
5. After the decision, the picture and everything read from it are deleted. What stays: who was
   checked, by whom, when, and until when the card is valid.
6. This demo accepts only example cards from Utopia, the made-up country of the standard. Other cards
   are refused and not kept.

## Consequences

**Good**
- No personal data leaves our computer, and it costs nothing.
- Clumsy forgeries are found: whoever changes the print often forgets the lines.

**Trade-offs**
- A careful forger calculates new check digits. This check can't find that.
- Passports have two longer lines and are not supported yet.
- Until the decision, the picture is in our database. Old undecided cards should be deleted after a
  few days; that is not built yet.

## When to change our mind

For real customers, a certified service that reads the chip in the card is the better choice.
