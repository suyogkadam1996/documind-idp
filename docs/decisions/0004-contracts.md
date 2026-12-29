# ADR 0004: Contracts: every term with its sentence, and a search for overlooked clauses

**Status:** accepted · **Date:** 2026-12-29

## Context

An invoice has sums that show mistakes. A contract has none. Two mistakes of an AI matter here:

- it **invents** or misreads a term;
- it **overlooks** a clause, for example that the contract renews itself. This is the worse one,
  because nobody misses what isn't shown.

## Decision

1. For each term, the AI copies the value and the full sentence it comes from. Code looks up the
   sentence in the contract and the value in the sentence.
2. Code searches for warning words ("renew", "increase", "exclusive", "compensation"). If the word is
   there, but the AI found no such clause, a person must look.
3. The terms are compared with our own limits in `data/records/contract_rules.csv`: how long, how much,
   how much notice. The finance team can change them without a programmer.
4. Code calculates the last day to cancel, not the AI.
5. A contract is never accepted without a person, even if every check says yes. Too long or too
   expensive can be allowed with a reason. Invented sentences can't.

Which kind of document it is, is decided by words where that is clear ("invoice", "agreement"). Only
if both or none appear, an AI is asked.

## Consequences

**Good**
- A person can check each term in seconds, because the sentence is shown.
- The dates nobody should forget are in one list (`documents.py deadlines`).

**Trade-offs**
- The warning words only know wordings we thought of, and only in English.
- Unusual risks outside the ten terms are not found. This helps with reading, but is not legal advice.
- The last day to cancel assumes that the notice counts back from the end of the term. A contract can
  say something else, for example "to the end of a quarter".
- Contracts as scans are not read: there would be no second reader for whole sentences.

## When to change our mind

If contracts with other wordings arrive often, measure how many clauses are overlooked, and let a
second AI search only for what is missing.
