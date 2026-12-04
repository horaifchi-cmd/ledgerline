# Deployment notes

Status: no deployment exists yet. Two options are proposed below and wait for the
owner's choice; this file then becomes the runbook.

## Hosting options for the beta (checked 4 December 2026)

Both use **Neon Free** for PostgreSQL. Limits change: recheck before signing up.

Neon Free ([plans](https://neon.com/docs/introduction/plans)): 1 GB storage per
project, 100 compute-hours a month, suspends after 5 minutes idle (cannot be
turned off), 6-hour restore window, 5 GB transfer a month.

### Option A: Render (web and API) + Neon. Recommended for the beta

[Render Free](https://render.com/docs/free):

- Services sleep after 15 minutes without traffic and take about a minute to
  wake. With two services, a first visit may wait for both.
- 750 instance-hours a month, shared by both services.
- Outbound SMTP (ports 25, 465, 587) is blocked, so use `EMAIL_PROVIDER=resend`
  (an HTTPS API), not `smtp`.
- Custom domains and TLS included. No persistent disk. May restart at any time.
- Render advises against free instances for production. Whether its terms allow
  commercial use on Free was not confirmed.
- Do not use Render's free PostgreSQL: it expires after 30 days.

### Option B: Google Cloud Run (web and API) + Neon

[Pricing](https://cloud.google.com/run/pricing): monthly free tier of 2 million
requests, 180,000 vCPU-seconds and 360,000 GiB-seconds (request-based billing).

- Needs a billing account with a payment card. The free tier does not cap
  spending, so set budget alerts and a maximum of one instance.
- Needs two Dockerfiles built from the repository root.
- A paid cloud, so better suited to a product that will charge. Custom-domain
  options and request-time limits still to be confirmed.

### Not proposed

- **Vercel Hobby (web):** secondary sources say it is limited to non-commercial
  use. The [fair-use page](https://vercel.com/docs/limits/fair-use-guidelines)
  as read did not say so and the terms were not read, so treat it as unsuitable
  until confirmed.
- **Netlify Free (web):** functions stop at
  [60 seconds](https://docs.netlify.com/build/functions/configuration/); report
  generation can run longer.
- **Cloudflare Workers Free (web):**
  [10 ms CPU per request](https://developers.cloudflare.com/workers/platform/limits/),
  judged too little to render this app.

### Needed with either

- A domain name (not free). [Resend Free](https://resend.com/pricing) allows 100
  emails a day and 3,000 a month; sending to other people needs a verified domain.
- **One instance of the API only:** rate limits and the generation lock live in
  memory.
- `APP_URL`, `WEB_ORIGINS`, a new `SESSION_SECRET`, `DEMO_MODE=false`. The demo-data
  banner stays until licensed data exists.
- A production seed that loads the instrument universe **without** the demo user
  (to be written).
- Scheduled database backups stored privately. This repository is public, so never
  as a workflow artifact here.
- Legal review, an operator name and a contact address (see `docs/legal/`).

## Payments (later, not built)

The owner's choice is YouCan Pay with prepaid plans and no automatic renewal.

## AI provider and user data

Development uses Google Gemini on its free tier (`AI_FREE_TIER=true`). Google's
pricing page states that free-tier content is used to improve its products.

**Before real users' reports are sent to any provider:** read that provider's
current data-use and retention terms, or switch to a paid plan whose terms
exclude training on your content. Then set `AI_FREE_TIER=false`, enter the real
token rates, and name the provider in the Privacy Policy. Only synthetic demo
data has been sent so far.
