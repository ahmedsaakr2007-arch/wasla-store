# Wasla releases

Vercel runs `python release_smoke.py` before deploying. The test starts the Vercel entrypoint with a new temporary database, checks the storefront and a read-only product route, and fails if either does not render. No production database or credentials are used. The production branch still deploys automatically when pushed.

After each release, run `python release_smoke.py --live` and check the rendered storefront, product page, and styles against the last good release. If a new deployment breaks production, confirm the previous deployment is healthy before using Vercel Instant Rollback. Hobby allows only the immediately previous production deployment. After a rollback, Vercel pauses automatic production-domain assignment; promote a verified fixed deployment to resume it. Never promote an unrelated build just to remove the rollback state.
