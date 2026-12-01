# Namecheap DNS

Safe DNS record changes for domains on Namecheap's DNS. Namecheap's API has no "add one record" call: `setHosts`
replaces the whole zone. `dns` therefore reads every record, saves a backup, writes them all back plus your one
change, re-reads, and verifies nothing else moved. Dry run is the default.

```bash
~/seedling/integrations/namecheap/dns get example.com
~/seedling/integrations/namecheap/dns upsert example.com app A 192.0.2.7              # shows the change
~/seedling/integrations/namecheap/dns upsert example.com app A 192.0.2.7 --apply      # writes + verifies
~/seedling/integrations/namecheap/dns upsert example.com @ TXT "site-verify=abc" --apply
~/seedling/integrations/namecheap/dns restore <organism>/.organism/backups/dns/example.com_<stamp>.json --apply
~/seedling/integrations/namecheap/smoke
```
A, AAAA, CNAME replace that host's record of the same type; TXT and MX are added beside existing ones; a CNAME next
to other records is refused. Domains not using Namecheap DNS are refused (the change would not take effect).
