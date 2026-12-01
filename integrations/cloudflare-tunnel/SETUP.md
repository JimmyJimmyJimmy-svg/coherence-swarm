# Cloudflare tunnel setup

1. Your domain's DNS must be on Cloudflare (free plan is fine).
2. Install `cloudflared` from Cloudflare's official packages (developers.cloudflare.com > Cloudflare Tunnel >
   Downloads). Check: `cloudflared --version`.
3. One-time login on the machine: `cloudflared tunnel login` (opens a browser; pick the zone). It writes
   `~/.cloudflared/cert.pem`, which can create tunnels and DNS records in that zone: keep it private.
4. Run `tunnel-setup` (see README). No `.env` key is needed; `CLOUDFLARE_TUNNEL_CONFIG` is optional.
5. `organism smoke cloudflare-tunnel`.

Cost: Cloudflare Tunnel is free.
