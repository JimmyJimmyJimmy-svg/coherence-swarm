# Google setup

1. console.cloud.google.com > create (or pick) a project > APIs & Services > **Library**: enable the APIs you use
   (Google Search Console API for smoke; Google Analytics Data API / Admin API for Analytics).
2. IAM & Admin > Service Accounts > Create. No project roles are needed for Search Console or Analytics (access is
   granted inside those products). Keys > Add key > JSON. Save the file outside any git repo, `chmod 600` it.
3. `.env`: `GOOGLE_APPLICATION_CREDENTIALS=/absolute/path/to/key.json`
4. Give the service account's email access where data lives:
   - Search Console: property > Settings > Users and permissions > Add user > Restricted (read)
   - Analytics: Admin > Property access management > add the email as Viewer
5. `organism smoke google`. Zero sites still passes; it means step 4 is not done yet.

Needs `openssl` on PATH. Cost: these APIs are free within Google's quotas.
