# Namecheap setup

1. namecheap.com > Profile > Tools > **API Access** > turn it on (Namecheap only enables API access for accounts that
   meet its requirements; the page says what they are).
2. On the same page, add the public IPv4 of the machine running the organism to the whitelist
   (`curl -s https://api.ipify.org` prints it). Calls from any other IP are refused.
3. `.env`: `NAMECHEAP_API_USER=<account user name>`, `NAMECHEAP_API_KEY=...`, `NAMECHEAP_CLIENT_IP=<that IP>`.
   Optional `NAMECHEAP_SMOKE_DOMAIN=example.com` makes smoke read that zone instead of listing domains.
4. `organism smoke namecheap`.

The API key has full account access (there are no scopes): keep it only in the organism `.env`.
Practice first on the sandbox (separate sandbox account): `NAMECHEAP_API_BASE=https://api.sandbox.namecheap.com/xml.response`.
Cost: the API is free.
