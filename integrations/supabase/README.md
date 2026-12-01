# Supabase

Database checks and safe table creation for organisms whose apps keep data in Supabase.

What the organism uses it for:
- `rls-check`: a daily sensor that finds tables anyone on the internet can read with your public key
  (row level security off + anon can SELECT), and SECURITY DEFINER functions anon can call
- `new-migration`: prints a migration for a new table that is hardened at creation (RLS on, anon revoked, a scoped
  policy if you ask for one, and a self-test that makes the migration fail if anon can read the table)
- `smoke`: proves the access token works and, optionally, that your project answers with its public key

```bash
~/seedling/integrations/supabase/smoke
~/seedling/integrations/supabase/rls-check                 # exit 1 if anything is exposed
~/seedling/integrations/supabase/rls-check --notify        # also send a Telegram alert on exposure
~/seedling/integrations/supabase/new-migration notes > supabase/migrations/20990101000000_notes.sql
~/seedling/integrations/supabase/new-migration notes --scope-column member_id --claim member_id --authenticated-read
```

Cron (daily, after `organism cron print` shows your paths):
`17 6 * * * cd <organism> && <kit>/integrations/supabase/rls-check --notify >/dev/null`

Rules the template encodes: never "create the table now, add RLS later" (the gap is readable by anyone); never
`grant ... to anon` on a table; every policy names a scope key, never `using (true)`; tables that must never be
reachable over the REST API go in a schema you do not expose.
All calls here are read-only; the migration is printed, you apply it with your own tooling.
