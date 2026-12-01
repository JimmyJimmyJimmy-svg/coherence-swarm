# GitHub

`smoke` proves the organism's token works (read-only `GET /user`) and reports what kind of token it is; for classic
tokens it lists the scopes and warns when they are broad. Agents use the token through `git` and the `gh` CLI
(`GH_TOKEN="$GITHUB_TOKEN" gh ...`); this integration only checks it.

```bash
~/seedling/integrations/github/smoke
```
GitHub Enterprise: set `GITHUB_API_BASE=https://<host>/api/v3`.
