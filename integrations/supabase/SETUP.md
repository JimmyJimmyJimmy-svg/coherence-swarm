# Supabase setup

1. supabase.com > Account > **Access Tokens** > Generate new token. Name it after the machine it lives on.
   As far as we know Supabase access tokens have no read-only scope: the token can do what your account can.
   Keep it only in `<organism>/.env`; if you can, use a separate member account that belongs only to the
   organization(s) the organism should see.
2. `.env`: `SUPABASE_ACCESS_TOKEN=sbp_...`
3. Optional project ping: Project > Settings > API: copy the project URL into `SUPABASE_URL` and the public
   (anon / publishable) key into `SUPABASE_ANON_KEY`. Never put the service-role / secret key in the organism `.env`
   unless a script of yours needs it; nothing in this integration does.
4. `organism smoke supabase`. Expect `SMOKE supabase PASS N project(s), M healthy`.

Cost: the Management API is free; queries run on your project's own compute.
