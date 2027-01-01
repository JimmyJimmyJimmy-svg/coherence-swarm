# Third-party software

No third-party code is bundled in this repository. The toolkit is bash and Python standard library only, plus
Node.js scripts for the optional browser module.

You install these yourself, under their own licences and terms, and only the ones you use:

| Tool | Used for | Licence and terms |
|---|---|---|
| Claude Code (`claude`) | claude pipe | Anthropic |
| Codex CLI (`codex`) | codex pipe | OpenAI (Apache-2.0 CLI; service terms apply) |
| Gemini CLI (`gemini`) | gemini pipe | Google (Apache-2.0 CLI; service terms apply) |
| Antigravity CLI (`agy`) | antigravity pipe | Google |
| Grok Build (`grok`) | grok pipe | xAI (Apache-2.0 CLI; service terms apply) |
| bubblewrap (`bwrap`) | sandbox of the grok pipe on Linux | LGPL-2.0-or-later (run as a separate program, not linked) |
| OpenCode (`opencode`) | open pipe | MIT |
| llama.cpp (`llama-server`) | optional local model for the open pipe | MIT |
| cloudflared | cloudflare-tunnel integration | Apache-2.0 |
| stripe-mock | optional offline Stripe smoke | MIT |
| Node.js + npm | browser module | MIT (Node.js); Artistic-2.0 (npm) |
| playwright-core (npm, pinned in `integrations/browser/package.json`) | browser module | Apache-2.0 (Microsoft) |
| Chromium (downloaded by Playwright's installer) | browser module | BSD-3-Clause and bundled third-party licences (The Chromium Authors) |
| openssl, jq, curl, git, gpg | runtime helpers | Apache-2.0 / MIT / curl / GPL-2.0 / GPL-3.0 (run as separate programs, not linked) |
