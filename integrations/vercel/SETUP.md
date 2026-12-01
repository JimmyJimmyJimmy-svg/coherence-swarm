# Vercel setup

1. vercel.com > Account Settings > **Tokens** > Create. Scope: only the team the organism deploys to. Set an
   expiration and put a reminder to rotate it.
2. `.env`: `VERCEL_TOKEN=...`. If your projects are in a team, also `VERCEL_TEAM_ID=team_...` (`VERCEL_ORG_ID`, the name the Vercel CLI uses, is accepted too)
   (Team > Settings > General > Team ID). Leave it empty for a personal account.
3. Optional: `VERCEL_SMOKE_PROJECT=<a throwaway project>` for `smoke --deploy`; `VERCEL_ENV_BLOCKLIST` with regexes
   of keys you decided must never live on the hosting platform (for example `SERVICE_ROLE,STRIPE_SECRET`).
4. `organism smoke vercel`. Expect `SMOKE vercel PASS signed in (...); N project(s) listed`.

Vercel tokens are not scoped by permission: a token can do anything its scope (team) allows. Keep it only on the
organism machine. Cost: reads are free; deployments count toward your plan's build limits.
