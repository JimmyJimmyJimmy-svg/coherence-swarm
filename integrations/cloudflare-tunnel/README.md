# Cloudflare tunnel

Expose one local service (a webhook receiver, a dashboard) on your own hostname without opening ports, through a
named Cloudflare tunnel run as a user systemd service.

```bash
~/seedling/integrations/cloudflare-tunnel/tunnel-setup hooks hooks.example.com http://127.0.0.1:8787           # dry run
~/seedling/integrations/cloudflare-tunnel/tunnel-setup hooks hooks.example.com http://127.0.0.1:8787 --apply   # create
systemctl --user daemon-reload && systemctl --user enable --now cloudflared-hooks
~/seedling/integrations/cloudflare-tunnel/smoke      # cloudflared installed + every generated config validates
```
`--apply` reuses an existing tunnel of that name, writes `<organism>/.organism/cloudflared/<name>.yml`, validates it,
routes the hostname, and writes `~/.config/systemd/user/cloudflared-<name>.service`. It never starts anything.
Anything you expose is public: put authentication (or a signature check) in front of the local service.
