#!/usr/bin/env bash
# speciation: steward + 2 sub-roots; bounds (6th child, 7th steward, depth 4, overlapping owns, bad slug); override; certify.
source "$(dirname "$0")/lib.sh"
new_org beta
check "grow steward-ops + 2 sub-roots" grow_ops
check "registry valid after growth" organism registry validate
d=stewards/ops/sub-roots/sub-billing
for f in CLAUDE.md AGENTS.md CANON.md .swarms/state.json .swarms/HANDOFF.md .claude/settings.json; do
  check "sub-billing has $f" test -e "$d/$f"
done
check "seed wall written" bash -c 'ls walls/steward-ops-to-sub-billing/*_SEED.json'
check "reply channel exists" test -d walls/sub-billing-to-steward-ops
check "state.json is valid JSON with anti_binder" jq -e '.anti_binder.statement' "$d/.swarms/state.json"
check "steward cluster lists sub-roots" test "$(organism registry get steward-ops cluster)" = '["sub-billing", "sub-support"]'
# bad slug
check_rc "bad slug refused (uppercase)" 1 organism speciate subroot Bad_Name --parent steward-ops --binder "x"
check_rc "reserved id refused" 1 organism speciate subroot walls --parent steward-ops --binder "x"
check_rc "duplicate id refused" 1 organism speciate subroot sub-billing --parent steward-ops --binder "x"
# overlapping owns
check_rc "owns overlapping a sibling refused" 1 organism speciate subroot sub-x --parent steward-ops --binder "x" \
  --owns 'stewards/ops/sub-roots/sub-billing/**'
check_rc "owns outside the parent refused" 1 organism speciate subroot sub-y --parent steward-ops --binder "x" \
  --owns 'elsewhere/**'
# children bound: 3 more ok (5 total), 6th refused
for n in sub-c sub-d sub-e; do check "child $n accepted" organism speciate subroot $n --parent steward-ops --binder "Child $n."; done
check_rc "6th child refused" 1 organism speciate subroot sub-f --parent steward-ops --binder "Child f."
# steward bound: root holds 6 when the sixth is a steward (steward-ops is the first)
for n in sales care money build; do check "steward $n accepted" organism speciate steward $n --binder "Steward $n."; done
check_rc "6th child of root refused when it is a sub-root" 1 organism speciate subroot sub-top --parent root --binder "Top."
check_rc "ORGANISM_MAX_CHILDREN=5 still holds stewards to five" 1 env ORGANISM_MAX_CHILDREN=5 \
  ORGANISM_BOUNDS_REASON="five is enough here" organism speciate steward parcels --binder "Parcels."
check "6th steward accepted" organism speciate steward parcels --binder "Steward parcels."
check "no override recorded for the 6th steward" bash -c '! organism registry get steward-parcels bounds_override | grep -q max_children'
check "registry valid with 6 stewards" organism registry validate
check_rc "7th steward refused" 1 organism speciate steward extra --binder "One too many."
check_rc "7th steward without a reason refused" 1 env ORGANISM_MAX_CHILDREN=7 organism speciate steward extra --binder "x"
check "7th steward accepted with a reason" env ORGANISM_MAX_CHILDREN=7 ORGANISM_BOUNDS_REASON="seven real domains" \
  organism speciate steward extra --binder "Allowed by override."
check "its override is recorded" bash -c 'organism registry get steward-extra bounds_override | grep -q "seven real domains"'
check "registry valid with the recorded 7th" organism registry validate
check "a registry with 6 sub-roots under one steward is invalid" bash -c 'cp .organism/registry.json r.bak
  jq "(.members[] | select(.id == \"sub-billing\")) as \$b | .members += [\$b | .id = \"sub-f\" | .owns = [\"stewards/ops/sub-roots/sub-f/**\"]]" r.bak > .organism/registry.json
  out="$(organism registry validate 2>&1)"; mv r.bak .organism/registry.json; grep -q "steward-ops: 6 children exceeds max 5" <<<"$out"'
# depth bound: level 3 ok, level 4 refused
check "level 3 accepted" organism speciate subroot sub-deep --parent sub-billing --binder "Deep one."
check_rc "level 4 refused" 1 organism speciate subroot sub-deeper --parent sub-deep --binder "Too deep."
check_rc "override without reason refused" 1 env ORGANISM_MAX_DEPTH=4 organism speciate subroot sub-deeper --parent sub-deep --binder "x"
check "override with reason accepted" env ORGANISM_MAX_DEPTH=4 ORGANISM_BOUNDS_REASON="test of the override" \
  organism speciate subroot sub-deeper --parent sub-deep --binder "Allowed by override."
check "override recorded in the registry" bash -c 'organism registry get sub-deeper bounds_override | grep -q "test of the override"'
check "registry valid with override" env ORGANISM_MAX_DEPTH=4 organism registry validate
# certification against a pattern index
idx="$T_TMP/index.md"; printf '# Pattern index\n| P-OPS-CLUSTER | a steward for an operations cluster |\n' > "$idx"
export ORGANISM_CANON_INDEX="$idx"
check_rc "certify with an unknown pattern refused" 1 organism speciate certify request sub-billing --pattern P-NOPE --evidence "x"
req="$(organism speciate certify request sub-billing --pattern P-OPS-CLUSTER --evidence "invoices need state across sessions")"
check "certification request wall written to root" test -f "$req"
check "request carries the elements check" jq -e '.payload.elements_present.canon == true' "$req"
cert="$(organism speciate certify grant "$req" --note "evidence is enough")"
check "certification wall written" test -f "$cert"
check "registry records the certification" test "$(organism registry get sub-billing certification)" = "$cert"
check "request wall completed" test "$(jq -r .status "$req")" = COMPLETED
if [[ -f "$T_KIT/theory/CANON_INDEX.md" ]]; then
  unset ORGANISM_CANON_INDEX
  check "certify request against the shipped index (P-INF-05)" organism speciate certify request sub-support --pattern P-INF-05 --evidence "support threads persist"
fi
done_t
