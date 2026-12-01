# Vercel

Hosting checks for organisms that deploy web apps to Vercel.

- `smoke`: who am I + list projects (read-only). `--deploy` makes one inert noindex PREVIEW deployment of
  `VERCEL_SMOKE_PROJECT`, and only if that project's production slot is already held.
- `deploy-guard --check <project>`: read-only. Exit 3 when the project has never had a production deployment.
  Vercel sends a new project's first deploy to production whatever target you ask for, so run this before the
  first real deploy; `--hold` fills the slot with an inert noindex placeholder.
- `env-audit <project>`: lists env var names and types (never values) and flags secret-looking names stored as plain
  text, secret-looking names with a browser-exposed prefix (`NEXT_PUBLIC_` ...), and names on your own blocklist.

```bash
~/seedling/integrations/vercel/smoke
~/seedling/integrations/vercel/deploy-guard --check my-site
~/seedling/integrations/vercel/env-audit my-site
```

Python use: `from vercel_api import Vercel; Vercel().projects()`.
