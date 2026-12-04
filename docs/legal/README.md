# Legal pages

**Status: Draft · needs legal review.** Nobody qualified has reviewed this wording.
It was written from what the application does. The public pages do not carry the
draft label, so **do not open the site to the public before a review.**

Text: `apps/web/lib/legal.ts`. Pages: `/privacy`, `/terms`, `/risk-disclaimer`.

## Needed from the owner

- `LEGAL_ENTITY_NAME` and `LEGAL_CONTACT_EMAIL` (web settings). Without them the
  pages say the contact address will be published before launch. The address is
  public: use one made for this.
- Governing law and courts: not written.
- Whether 18 is the right minimum age (assumed in the Terms).
- Refund and payment terms, before any paid plan is sold.

## Account deletion

Settings → Delete account removes the person's data. A nameless user row and the
credit ledger lines remain, plus a keyed fingerprint of the address for the rest of
the month (`deleted_accounts`; expired rows are removed at the next deletion).

## What the wording promises that the product does not yet do

- No data export tool.
- Sign-in records (email, IP) of accounts that are not deleted are never purged.
- Fingerprints are purged only when another account is deleted.
- Backups made with `scripts/backup-db.sh` keep deleted data until you delete the
  files. Decide how long to keep them.

## Review again when

Market data, payments, analytics, a new processor, or a different AI provider or
plan is added.
