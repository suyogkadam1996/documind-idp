# ADR 0003: Two readers for scans and photos

**Status:** accepted · **Date:** 2026-12-29

## Context

For a PDF with text inside, code looks up every value on the page (ADR 0001). A scan or photo has no
letters inside, so there is nothing to look up. An AI that understands pictures can read it, but it
can also fill a gap with a guess. A guessed total even fits all the sums, because the AI can add.

Ways to read a picture:

- **Only text recognition (OCR).** Finds the letters, but doesn't know which number is the total.
- **Only an AI that sees.** Finds the fields, but nobody notices a guess.
- **The same AI twice.** Tends to make the same mistake twice, and costs twice the free limit.
- **Both kinds together.** They work in different ways, so they rarely make the same mistake.

## Decision

1. The AI looks at the picture and fills in the form. It is told to leave covered values empty.
2. A text recogniser (RapidOCR) reads the same picture on our own computer, without internet.
3. A value counts only if both see it. All other checks stay the same.
4. Names of goods and labels are the exception: they decide nothing, and "5 l" easily becomes "5 I".
5. The recogniser goes first. If it finds almost nothing, the picture is too bad, and we don't ask
   the AI at all.
6. If the readers disagree, a person looks at the picture and types what is there. For this field, the
   person is the witness. It is written down, and all other checks still count.

## Consequences

**Good**
- A guessed value is found, even if it is the right one.
- Works with different designs, and for free.

**Trade-offs**
- More pictures than text PDFs wait for a person.
- The recogniser needs some seconds per page and several hundred MB of memory.
- On a picture, our code can't stop a person from typing something else than what is printed.
- A value that the AI leaves out is only noticed if the form requires it. A covered due date is not.
- Bank account numbers inside a picture reach the AI company, because the gateway's privacy filter
  only works on text. The documents here are made up. Real ones would need an AI under contract, or
  one that runs in-house.
- The gateway's attack detector can't look into pictures either. For now, only the checks protect
  against orders written on a photo.

## When to change our mind

If the two readers almost never disagree on real documents, the check costs more than it helps. If
they disagree too often, try another recogniser before loosening the rule.
