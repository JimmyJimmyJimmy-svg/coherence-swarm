#!/usr/bin/env python3
"""organism agents-md [--report] — keep AGENTS.md -> CLAUDE.md symlinks in every member directory.

Codex, OpenCode and Antigravity load AGENTS.md the way Claude Code loads CLAUDE.md (Grok Build reads either, once); a symlink keeps one charter for
every pipe. A hand-written AGENTS.md (a regular file) is left alone and reported as MANUAL.
States: SYMLINK_OK, CREATED, WRONG_TARGET, MANUAL, NO_CLAUDE_MD.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "lib"), str(HERE.parents[1] / "core" / "registry"), str(HERE)]
import organism_common as oc  # noqa: E402
import reg  # noqa: E402


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    report = "--report" in argv
    root = oc.org_root()
    bad = 0
    for m in reg.load(root)["members"]:
        d = root / m["dir"]
        a = d / "AGENTS.md"
        if report:
            if a.is_symlink():
                st = "SYMLINK_OK" if os.readlink(a) == "CLAUDE.md" else "WRONG_TARGET"
            elif a.exists():
                st = "MANUAL"
            else:
                st = "MISSING" if (d / "CLAUDE.md").exists() else "NO_CLAUDE_MD"
        else:
            import scaffold
            st = scaffold.mirror_agents_md(d)
        bad += st in ("WRONG_TARGET", "MISSING", "NO_CLAUDE_MD")
        print(f"{st:<13} {m['id']:<24} {m['dir']}/AGENTS.md")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
