# Legal pages

**Status: Draft · needs legal review.** Nobody qualified has reviewed this wording.
It was written from what the application does. The public pages do not carry the
draft label, so **do not open the site to the public before a review.**

Text: `apps/web/lib/legal.ts`. Pages: `/privacy`, `/terms`, `/risk-disclaimer`.

## Needed from the owner

- `LEGAL_ENTITY_NAME` and `LEGAL_CONTACT_EMAIL` (web settings). Without them the
  pages say the contact address will be published before launch.
- Governing law and courts: not written.
- Whether 18 is the right minimum age (assumed in the Terms).
- Refund and payment terms, before any paid plan is sold.

## What the wording promises that the product does not yet do

- Account deletion is by request only, with no tool behind it. Credit history lines
  cannot be edited and block deleting a user row, so a procedure that removes or
  anonymises personal data is needed before the first real request.
- No data export tool.
- Old sign-in records (email, IP) are never purged.

## Review again when

Market data, payments, analytics, a new processor, or a different AI provider or
plan is added.
