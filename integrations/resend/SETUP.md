# Resend setup

1. resend.com > Domains > add your domain and create the DNS records it shows (the `namecheap` integration can add
   them: `integrations/namecheap/dns upsert example.com <host> TXT "<value>"`). Wait for "verified".
2. API Keys > Create. Permission **Sending access**, limited to that domain, is enough to send. Choose Full access
   only if you want `smoke` to list domains.
3. `.env`: `RESEND_API_KEY=re_...` and `RESEND_FROM=alerts@example.com` (an address on the verified domain; a bare
   address is safest, some setups reject a "Name <addr>" value).
4. `organism smoke resend`, then `organism smoke resend --send --to you@example.com`.

Cost: Resend has a free tier with a daily cap; check their pricing page for current limits.
