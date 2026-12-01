# Google (Search Console, Analytics, other Google APIs)

Mints short-lived access tokens from a service-account key with only python3 + openssl (no Google library), so
sensors can read Search Console, Analytics and other Google APIs.

```bash
~/seedling/integrations/google/smoke                                  # token + list Search Console sites (read-only)
TOKEN=$(~/seedling/integrations/google/token webmasters.readonly)   # stdout only: pipe it, never save it
curl -s -H "Authorization: Bearer $TOKEN" https://www.googleapis.com/webmasters/v3/sites
```
Scopes: short names (`webmasters.readonly`, `analytics.readonly`) or full URLs. Ask for read-only scopes unless a
script really writes. Python: `from google_auth import access_token`.
