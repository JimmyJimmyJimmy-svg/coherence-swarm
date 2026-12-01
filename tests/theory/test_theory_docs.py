#!/usr/bin/env python3
"""Hermetic checks on theory/: required files, the machine-readable canon index, internal references, glossary
coverage, and that every rule id the theory cites exists in the generated FORMULAS.md. Exit 0 = pass, 1 = fail."""
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
TH = KIT / "theory"
fails = []


def fail(msg):
    fails.append(msg)


REQUIRED = ["README.md", "COHERENCE.md", "GLOSSARY.md", "WHEN_TO_CITE.md", "SEEDING_PROTOCOL.md",
            "SPECIATION_TRIGGERS.md", "FILESYSTEM_PATTERN.md", "WHY_THREE_BUDGETS.md", "ANTI_BINDERS.md",
            "FALSIFIABLE_TESTS.md", "BROKERING.md", "OPERATIONS_CANON.md", "CANON_INDEX.md",
            "canon/README.md", "canon/SUBAGENT_CANON.md", "canon/SWARM_ARCHITECTURE_CANON.md",
            "canon/BOUNDARY_ALIGNMENT_CANON.md", "patterns/README.md"]
for r in REQUIRED:
    if not (TH / r).is_file():
        fail(f"missing theory/{r}")

docs = {p: p.read_text() for p in TH.rglob("*.md")}

# 1. Canon index table: markers, exact header, 4 columns, unique ids, one pattern file per id.
idx = (TH / "CANON_INDEX.md").read_text() if (TH / "CANON_INDEX.md").is_file() else ""
m = re.search(r"<!-- canon-index:begin -->\n(.*?)\n<!-- canon-index:end -->", idx, re.S)
ids = []
if not m:
    fail("CANON_INDEX.md: table markers missing")
else:
    rows = [r for r in m.group(1).splitlines() if r.strip()]
    if rows[0].strip() != "| Pattern id | Name | When MANDATORY | Check |":
        fail(f"CANON_INDEX.md: header changed: {rows[0]!r}")
    for r in rows[2:]:
        cells = [c.strip() for c in r.strip().strip("|").split("|")]
        if len(cells) != 4 or not all(cells):
            fail(f"CANON_INDEX.md: bad row: {r!r}")
            continue
        if not re.fullmatch(r"P-[A-Z]{3}-\d{2}", cells[0]):
            fail(f"CANON_INDEX.md: bad id {cells[0]!r}")
        ids.append(cells[0])
        if not (TH / "patterns" / f"{cells[0]}.md").is_file():
            fail(f"CANON_INDEX.md: no patterns/{cells[0]}.md")
    if len(ids) != len(set(ids)) or not ids:
        fail("CANON_INDEX.md: ids empty or duplicated")
for p in (TH / "patterns").glob("P-*.md"):
    if p.stem not in ids:
        fail(f"patterns/{p.name} has no row in CANON_INDEX.md")

# 2. Backticked references to theory files resolve (member files and placeholders excluded).
MEMBER_FILES = {"CANON.md", "CLAUDE.md", "AGENTS.md", "HANDOFF.md", "NOTES.md", "DONE.md"}
for p, text in docs.items():
    for ref in re.findall(r"`([A-Za-z0-9_./-]+\.md)`", text):
        if ref in MEMBER_FILES or "<" in ref or ref.startswith(("stewards/", "walls/", "archive/", ".swarms/")):
            continue
        if not any((b / ref).is_file() for b in (p.parent, TH, KIT)):
            fail(f"{p.relative_to(TH)}: reference `{ref}` does not resolve")

# 3. Glossary defines the organism's core vocabulary.
glo = (TH / "GLOSSARY.md").read_text() if (TH / "GLOSSARY.md").is_file() else ""
defined = {t.lower() for t in re.findall(r"^\*\*([^*]+?)\*\*", glo, re.M)}
defined = {re.sub(r"\s*\(.*\)$", "", d.rstrip(".")) for d in defined}
for term in ["organism", "root", "steward", "sub-root", "speciation", "binder", "anti-binder", "wall", "patch",
             "surprise", "archive", "canon", "member", "registry", "pipe", "kit", "certifier", "canon-fill",
             "helper", "checker", "lens", "tier"]:
    if term not in defined:
        fail(f"GLOSSARY.md: term not defined: {term}")

# 4. Every F-CT / F-DRIFT / SA / SW id cited in theory exists in the generated FORMULAS.md (skip if not rendered yet).
formulas = TH / "FORMULAS.md"
if formulas.is_file():
    ftext = formulas.read_text()
    cited = set()
    for p, text in docs.items():
        if p.name == "FORMULAS.md":
            continue
        cited |= set(re.findall(r"\b(F-CT-\d+|F-DRIFT-\d+|SA-\d+b?|SW-\d+)\b", text))
    for cid in sorted(cited):
        if not re.search(r"\b" + re.escape(cid) + r"\b", ftext):
            fail(f"cited id {cid} not found in FORMULAS.md")

# 5. The angle form must not be prescribed for agent / member boundaries: every sin² mention is scoped.
for p, text in docs.items():
    if p.name == "FORMULAS.md":
        continue
    for line in text.splitlines():
        if "sin²" in line or "sin^2" in line:
            if not re.search(r"not|scoped|never|Never|crystal|source", line):
                fail(f"{p.relative_to(TH)}: unscoped angle form: {line.strip()[:80]}")

if fails:
    print("\n".join("FAIL " + f for f in fails))
    print(f"test_theory_docs: FAIL ({len(fails)})")
    sys.exit(1)
print(f"test_theory_docs: PASS ({len(docs)} docs, {len(ids)} patterns)")
