#!/usr/bin/env bash
# init: layout, registry, .env mode, git, hooks, refusals.
source "$(dirname "$0")/lib.sh"
new_org alpha
for f in CLAUDE.md AGENTS.md CANON.md .swarms/state.json .swarms/HANDOFF.md .organism/organism.json \
         .organism/registry.json .organism/urgent_hmac.key .env .gitignore .claude/settings.json \
         walls/state.json patches/state.json surprises/state.json archive/state.json; do
  check "init made $f" test -e "$f"
done
check "AGENTS.md is a symlink to CLAUDE.md" test "$(readlink AGENTS.md)" = CLAUDE.md
check ".env mode 600" test "$(stat -c %a .env)" = 600
check "urgent key mode 600" test "$(stat -c %a .organism/urgent_hmac.key)" = 600
check "git repository created" git rev-parse --is-inside-work-tree
check "registry valid" organism registry validate
check "root binder in registry" test "$(organism registry get root binder)" = "Test organism alpha."
check "rules block filled in root charter" grep -q 'F-CT-12' CLAUDE.md
check ".gitignore ignores .env" grep -qx '.env' .gitignore
check "hooks current" organism hooks install --check
check_rc "second init refused" 1 organism init "$T_TMP/alpha"
check_rc "init inside the toolkit refused" 1 organism init "$T_KIT/tmp-should-not-exist"
check "nothing written in the toolkit" test ! -e "$T_KIT/tmp-should-not-exist"
check "doctor passes" organism doctor
done_t
