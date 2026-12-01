# GitHub setup

1. github.com > Settings > Developer settings > **Fine-grained tokens** > Generate new token.
2. Resource owner: you or the organization. Repository access: **Only select repositories** (the ones the
   organism works on). Expiration: set one.
3. Repository permissions, minimum:
   - Metadata: Read (always required)
   - Contents: Read (Read and write if agents push commits)
   - Pull requests: Read and write only if agents open pull requests
   - Issues: Read and write only if agents file issues
   Leave Administration, Secrets, Workflows and everything else at No access.
4. `.env`: `GITHUB_TOKEN=github_pat_...`
5. `organism smoke github`. Expect `SMOKE github PASS authenticated; fine-grained token`.

Classic tokens (`ghp_`) work but cover every repository you can reach; prefer fine-grained. Cost: free.
