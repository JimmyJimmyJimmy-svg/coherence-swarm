#!/usr/bin/env bash
# Regression tests for the independent-check defects of 2026-12-02: cron lines group correctly under sh, one .env
# precedence rule in every loader, short URGENT keys refused, non-numeric bounds refused cleanly, reserved steward names.
set -uo pipefail
. "$(dirname "$0")/lib.sh"
T="$(mktemp -d /tmp/seedling-fix-XXXXXX)"; trap 'rm -rf "$T" "${T_TMP:-}"' EXIT   # keep lib.sh's cleanup too
fail=0; ok() { echo "ok - $*"; }; bad() { echo "not ok - $*"; fail=1; }
org="$T/org"; organism init "$org" --name fixorg --binder "Test binder." --no-git >/dev/null 2>&1 || bad "init"
export ORGANISM_ROOT="$org"
# 1 cron: run the generated rules-check line with a passing check: no surprise may be filed
line="$(organism cron print | grep 'rules check' | sed -E 's/^([^ ]+ +){5}//')"
before="$(find "$org/surprises" -name '*.json' ! -name state.json | wc -l)"
sh -c "$line" >/dev/null 2>&1
after="$(find "$org/surprises" -name '*.json' ! -name state.json | wc -l)"
[[ "$before" == "$after" ]] && ok "cron rules-check line files nothing when the check passes" || bad "cron line filed a surprise on PASS"
# 2 env precedence: empty first line, value appended later -> value wins in bash and python loaders
printf 'FIXTEST_KEY=\nFIXTEST_KEY=second\n' >> "$org/.env"
v_sh="$(unset FIXTEST_KEY; bash -c 'source "$0/lib/common.sh"; load_env; printf %s "$FIXTEST_KEY"' "$T_KIT")"
v_py="$(unset FIXTEST_KEY; python3 -c 'import sys; sys.path.insert(0, sys.argv[1]+"/lib"); import organism_common as oc, os; oc.load_env(); print(os.environ.get("FIXTEST_KEY",""), end="")' "$T_KIT")"
[[ "$v_sh" == second && "$v_py" == second ]] && ok "loaders agree: last non-empty wins" || bad "loaders disagree (sh=$v_sh py=$v_py)"
# 3 short URGENT key refused
organism urgent send root --message "x" >/dev/null 2>&1 && ok "urgent works with the init key" || bad "urgent failed with a valid key"
printf '\n' > "$org/.organism/urgent_hmac.key"
out="$(organism urgent send root --message "x" 2>&1)" && bad "urgent accepted an empty key" || { [[ "$out" == *"too short"* ]] && ok "urgent refuses an empty key" || bad "urgent failed for another reason: $out"; }
# 4 non-numeric bound -> clean refusal (no traceback)
out="$(ORGANISM_MAX_DEPTH=abc organism speciate steward ops --binder "b" 2>&1)"; rc=$?
[[ $rc != 0 && "$out" != *Traceback* ]] && ok "non-numeric bound refused cleanly" || bad "bound: rc=$rc"
# 5 reserved steward name
organism speciate steward root --binder "b" >/dev/null 2>&1 && bad "steward 'root' accepted" || ok "steward 'root' refused"
# 6 recheck: 'owner' is reserved (its walls are the human approval channel)
organism speciate subroot owner --parent root --binder "b" >/dev/null 2>&1 && bad "member 'owner' accepted" || ok "member 'owner' refused"
# 7 recheck: bash loader trims spaces and CR like the Python loader
printf 'FIXTRIM=  spaced  \r\nFIXBLANK=   \n' >> "$org/.env"
v="$(unset FIXTRIM FIXBLANK; bash -c 'source "$0/lib/common.sh"; load_env; printf "[%s][%s]" "$FIXTRIM" "${FIXBLANK-unset}"' "$T_KIT")"
[[ "$v" == "[spaced][unset]" ]] && ok "bash loader trims and treats blank as unset" || bad "bash loader: $v"
# 8 recheck: python 3.8 support: 3.9+ annotation syntax needs the future import; no 3.9+ stdlib calls we know of
python3 - "$T_KIT" <<'PY2' && ok "python 3.8: future import where needed, no 3.9+ calls" || bad "python 3.8 support"
import ast, pathlib, re, sys
bad = []
for p in pathlib.Path(sys.argv[1]).rglob("*"):
    if not p.is_file() or "stub_bin" in p.parts: continue
    try: t = p.read_text()
    except Exception: continue
    if not (p.suffix == ".py" or t.startswith("#!/usr/bin/env python3")): continue
    try: ast.parse(t, feature_version=(3, 8))
    except SyntaxError as e: bad.append(f"{p}:{e.lineno} grammar"); continue
    if re.search(r"(\|\s*None|\b(list|dict|tuple|set|type)\[)", t) and "from __future__ import annotations" not in t:
        bad.append(f"{p}: 3.9+ annotations without future import")
    if re.search(r"\.(is_relative_to|removeprefix|removesuffix)\(", t):
        bad.append(f"{p}: 3.9+ stdlib call")
print("\n".join(bad), file=sys.stderr)
sys.exit(1 if bad else 0)
PY2
exit $fail
