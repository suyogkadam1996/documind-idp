# ADR 0006: Damage claims: pictures are judged without knowing the claim

**Status:** accepted · **Date:** 2026-12-29

## Context

A claim is an email with photos, sometimes a short video, and a screenshot of the delivery page. The
documents are not the hard part. The hard part is: is it true? Two dangers:

- An AI that is asked "Do you see the broken leg?" easily says yes.
- A photo can be real, but belong to somebody else's chair.

## Decision

1. The message, the pictures and the screenshot are three separate questions. The AI that looks at the
   pictures is never told what the customer wrote. Code compares the answers.
2. An AI for pictures can't watch a video. Code takes 4 pictures per second, drops the blurry ones and
   keeps up to 6 that are as different as possible.
3. Each picture gets a fingerprint of what it shows (perceptual hash). A photo that was already sent
   for another order is found, even if it was made smaller, saved again or mirrored. This can't be
   overruled.
4. The delivery date comes from the screenshot and needs both readers (ADR 0003).
5. The order must belong to the sender. If not, the message doesn't say whose order it is.
6. The refund is calculated from our own price.
7. A claim never pays out without a person. No visible damage, another kind of damage, fewer pieces
   than claimed or a late claim can be accepted with a reason: an AI can overlook a thin scratch.
8. If an ID card is attached, nothing is sent to an AI, and the email is not kept.

## Consequences

**Good**
- The AI can't be led by the message, because it doesn't know it.
- A person sees in one list what fits and what doesn't, and what an approval would cost.

**Trade-offs**
- The fingerprint misses a photo that was cut by about 10% or more on each side, or taken again.
- One picture shows one side. We count the best single picture and don't add pictures up, because the
  same chair is often on several.
- Up to four questions per claim, so the free limit allows fewer claims than invoices.
- A sender address can be faked. In a real shop, claims would come from a signed-in customer account.
- The AI can't see if a photo was made by an AI.
- Every email is treated as a claim for now.

## When to change our mind

If fraud becomes a real cost, ask for pictures taken inside our own app, where date and place are known.
