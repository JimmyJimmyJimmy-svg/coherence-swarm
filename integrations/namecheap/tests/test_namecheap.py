#!/usr/bin/env python3
"""Hermetic tests for integrations/namecheap (fake XML API on 127.0.0.1; zone kept in memory)."""
import json, sys, unittest
from pathlib import Path
from xml.sax.saxutils import quoteattr

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import FakeAPI, make_organism, run, last_line  # noqa: E402

S = HERE.parent
ENV = {"NAMECHEAP_API_USER": "demo", "NAMECHEAP_API_KEY": "k" * 20, "NAMECHEAP_CLIENT_IP": "192.0.2.10"}
XMLNS = 'xmlns="http://api.namecheap.com/xml.response"'


def fake(api, zone, ours=True, corrupt_after_set=False):
    st = {"sets": 0}
    def ok(inner):
        return 200, f'<?xml version="1.0"?><ApiResponse Status="OK" {XMLNS}><CommandResponse>{inner}</CommandResponse></ApiResponse>'
    def handle(r):
        p = {k: v[0] for k, v in (r["query"] if r["method"] == "GET" else r["form"]).items()}
        if p.get("ApiKey") != ENV["NAMECHEAP_API_KEY"]:
            return 200, f'<ApiResponse Status="ERROR" {XMLNS}><Errors><Error Number="1011102">API Key is invalid or API access has not been enabled</Error></Errors></ApiResponse>'
        cmd = p["Command"]
        if cmd == "namecheap.domains.getList":
            return ok('<DomainGetListResult><Domain Name="example.com"/><Domain Name="example.net"/></DomainGetListResult>')
        if cmd == "namecheap.domains.dns.getHosts":
            hosts = "".join(f'<host Name={quoteattr(h["Name"])} Type="{h["Type"]}" Address={quoteattr(h["Address"])} TTL="{h["TTL"]}" MXPref="10"/>' for h in zone)
            return ok(f'<DomainDNSGetHostsResult Domain="example.com" EmailType="NONE" IsUsingOurDNS="{str(ours).lower()}">{hosts}</DomainDNSGetHostsResult>')
        if cmd == "namecheap.domains.dns.setHosts":
            st["sets"] += 1
            zone.clear(); i = 1
            while f"HostName{i}" in p:
                zone.append({"Name": p[f"HostName{i}"], "Type": p[f"RecordType{i}"], "Address": p[f"Address{i}"], "TTL": p[f"TTL{i}"]}); i += 1
            if corrupt_after_set:
                zone.pop()
            return ok('<DomainDNSSetHostsResult IsSuccess="true"/>')
        return 200, f'<ApiResponse Status="ERROR" {XMLNS}><Errors><Error>unknown</Error></Errors></ApiResponse>'
    api.route("GET", "/xml.response", handle); api.route("POST", "/xml.response", handle)
    return st


def zone0():
    return [{"Name": "@", "Type": "A", "Address": "192.0.2.1", "TTL": "1800"},
            {"Name": "www", "Type": "CNAME", "Address": "example.com.", "TTL": "1800"},
            {"Name": "@", "Type": "TXT", "Address": "v=spf1 -all", "TTL": "1800"}]


class T(unittest.TestCase):
    def org(self, api, **kw):
        return make_organism({**ENV, "NAMECHEAP_API_BASE": api.base + "/xml.response", **kw})

    def test_smoke(self):
        self.assertIn("SKIP missing NAMECHEAP_API_USER", last_line(run(S / "smoke", root=make_organism())))
        with FakeAPI() as api:
            fake(api, zone0())
            cp = run(S / "smoke", root=self.org(api))
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr); self.assertIn("2 domain(s)", last_line(cp))
            cp = run(S / "smoke", root=self.org(api, NAMECHEAP_SMOKE_DOMAIN="example.com"))
            self.assertIn("3 DNS record(s)", last_line(cp))
            cp = run(S / "smoke", root=self.org(api, NAMECHEAP_API_KEY="bad"))
            self.assertEqual(cp.returncode, 1); self.assertIn("API Key is invalid", last_line(cp))

    def test_upsert_dry_run_apply_and_keep_others(self):
        zone = zone0()
        with FakeAPI() as api:
            st = fake(api, zone)
            root = self.org(api)
            cp = run(S / "dns", "upsert", "example.com", "app", "A", "192.0.2.7", root=root)
            self.assertEqual(cp.returncode, 0); self.assertIn("dry run", cp.stdout); self.assertEqual(st["sets"], 0)
            cp = run(S / "dns", "upsert", "example.com", "app", "A", "192.0.2.7", "--apply", root=root)
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr); self.assertIn("applied and verified", cp.stdout)
            self.assertEqual(len(zone), 4)
            self.assertIn({"Name": "@", "Type": "TXT", "Address": "v=spf1 -all", "TTL": "1800"}, zone)
            # idempotent; replace keeps one A for the host; TXT adds beside
            self.assertIn("already set", run(S / "dns", "upsert", "example.com", "app", "A", "192.0.2.7", "--apply", root=root).stdout)
            run(S / "dns", "upsert", "example.com", "app", "A", "192.0.2.8", "--apply", root=root)
            self.assertEqual([h["Address"] for h in zone if h["Name"] == "app"], ["192.0.2.8"])
            run(S / "dns", "upsert", "example.com", "@", "TXT", "site-verify=abc", "--apply", root=root)
            self.assertEqual(sum(1 for h in zone if h["Type"] == "TXT"), 2)
            backups = sorted((root / ".organism/backups/dns").glob("example.com_*.json"))
            self.assertTrue(backups)
            self.assertEqual(len(json.loads(backups[0].read_text())["hosts"]), 3)

    def test_conflicts_and_refusals(self):
        with FakeAPI() as api:
            st = fake(api, zone0())
            root = self.org(api)
            self.assertEqual(run(S / "dns", "upsert", "example.com", "@", "CNAME", "x.example.net.", "--apply", root=root).returncode, 1)
            self.assertEqual(run(S / "dns", "upsert", "example.com", "www", "A", "192.0.2.9", "--apply", root=root).returncode, 1)
            self.assertEqual(st["sets"], 0)
        with FakeAPI() as api:
            st = fake(api, zone0(), ours=False)
            cp = run(S / "dns", "upsert", "example.com", "app", "A", "192.0.2.7", "--apply", root=self.org(api))
            self.assertEqual(cp.returncode, 1); self.assertIn("does not use Namecheap DNS", cp.stderr); self.assertEqual(st["sets"], 0)

    def test_verify_failure_and_restore(self):
        zone = zone0()
        with FakeAPI() as api:
            fake(api, zone, corrupt_after_set=True)
            root = self.org(api)
            cp = run(S / "dns", "upsert", "example.com", "app", "A", "192.0.2.7", "--apply", root=root)
            self.assertEqual(cp.returncode, 1); self.assertIn("VERIFY FAILED", cp.stdout)
        bk = sorted((root / ".organism/backups/dns").glob("*.json"))[0]
        with FakeAPI() as api:
            fake(api, zone)
            root2 = self.org(api)
            self.assertIn("dry run", run(S / "dns", "restore", bk, root=root2).stdout)
            cp = run(S / "dns", "restore", bk, "--apply", root=root2)
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
            self.assertEqual(sorted((h["Name"], h["Type"], h["Address"]) for h in zone),
                             sorted((h["Name"], h["Type"], h["Address"]) for h in zone0()))


if __name__ == "__main__":
    unittest.main(verbosity=1)
