# Deployment notes

Status: no deployment exists yet. Hosting is chosen in the deployment step, which
will turn this file into a runbook.

## AI provider and user data

Development uses Google Gemini on its free tier (`AI_FREE_TIER=true`). Google's
pricing page states that free-tier content is used to improve its products.

**Before real users' reports are sent to any provider:** read that provider's
current data-use and retention terms, or switch to a paid plan whose terms
exclude training on your content. Then set `AI_FREE_TIER=false`, enter the real
token rates, and name the provider in the Privacy Policy. Only synthetic demo
data has been sent so far.
