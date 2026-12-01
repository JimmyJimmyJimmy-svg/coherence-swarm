# Browser setup

1. Node.js 18 or newer with npm (`node --version`).
2. `organism browser setup` — installs `playwright-core` (pinned in `package.json`) into
   `integrations/browser/node_modules/` and downloads the matching Chromium into Playwright's cache
   (`~/.cache/ms-playwright`, about 150 MB). Nothing is installed system-wide. Playwright's installer also removes
   browser builds in that cache that no installed Playwright version uses any more; if other projects on the box
   share the cache, they may need to re-download theirs (or set `PLAYWRIGHT_BROWSERS_PATH` to a separate cache).
   - The same thing by hand: `cd integrations/browser && npm install && npx playwright-core install chromium`
     (`npx playwright install chromium` is the equivalent command of the full `playwright` package).
   - Linux servers may lack libraries Chromium needs: `organism browser setup --with-deps` (uses sudo and apt).
   - Already have Playwright? `BROWSER_PLAYWRIGHT=/path/to/node_modules/playwright-core` uses it instead.
   - Prefer a system browser? `BROWSER_CHROMIUM_PATH=/usr/bin/chromium` (it must be a version Playwright supports).
   - Running as root or in a container without user namespaces: `BROWSER_NO_SANDBOX=1`.
3. `organism browser doctor` (or `organism smoke browser`) — Chromium starts and renders a page.
4. Optional: `bash integrations/browser/tests/test_cli.sh` and, with Chromium, `BROWSER_TESTS_REQUIRED=1 bash
   tests/run_all.sh`.

Licences: Playwright is Apache-2.0 (Microsoft); Chromium is BSD-3-Clause with bundled third-party licences
(Google and the Chromium authors). Both are downloaded by you from their publishers and are not part of this
repository. Cost: none.

Box sizing: each browser uses roughly 200-500 MB. `BROWSER_SLOTS` (default 2) caps how many run at once across all
members; `BROWSER_MIN_FREE_MB` (default 700) makes them wait while memory is short.
