#!/usr/bin/env bash
# capture: states, signed-in routes (state saved by the login flow), app shell growth, overflow and blocked writes.
source "$(dirname "$0")/lib.sh"
need_browser; start_fixture
env FIXTURE_PASSWORD=fixture-password "$BR" flow "$B_MOD/templates/login.example.json" --base "$BASE" --out "$T_TMP/login" --save-storage "$T_TMP/auth/owner.json" >/dev/null 2>&1 || { echo "login flow failed"; exit 1; }
echo "== capture"
check_rc "example route list captures cleanly" 0 "$BR" capture --routes "$B_MOD/templates/routes.example.json" --base "$BASE" --out "$T_TMP/cap" --auth "$T_TMP/auth" --widths 1440,390 --themes light
n=$(ls "$T_TMP/cap"/*.png | wc -l); [[ $n == 16 ]] && pass "16 shots (8 route-states x 2 widths)" || failt "$n shots, want 16"
has "signed-in route reached its page" "$T_TMP/cap/capture.jsonl" '"route":"account".*"url":"/account.html"'
has "app shell grown to full content" "$T_TMP/cap/capture.jsonl" '"route":"orders","state":"default".*"content_height"'
has "primary action measured" "$T_TMP/cap/capture.jsonl" '"cta_in_first_view":true'
printf '{"routes":[{"id":"wide","path":"/broken.html","states":["default"]},{"id":"form","path":"/signup.html","states":["sent"],"stateSteps":{"sent":[{"fill":{"label":"Email","value":"x@example.com"}},{"click":{"role":"button","name":"Send"}},{"wait":500}]}}]}' >"$T_TMP/r2.json"
check_rc "overflow and data-changing requests are problems" 1 "$BR" capture --routes "$T_TMP/r2.json" --base "$BASE" --out "$T_TMP/cap2" --widths 390 --themes light --block-mutations
has "sideways scroll reported" "$T_TMP/cap2/INDEX.md" "scrolls sideways"
has "blocked write reported" "$T_TMP/cap2/INDEX.md" "POST /api/signup.*blocked"
echo "== expired sign-in and empty captures (checker findings 4, 10)"
mkdir -p "$T_TMP/badauth"; echo '{"cookies":[],"origins":[]}' >"$T_TMP/badauth/owner.json"
check_rc "expired saved sign-in is a problem" 1 "$BR" capture --routes "$B_MOD/templates/routes.example.json" --base "$BASE" --auth "$T_TMP/badauth" --only account --widths 1440 --themes light --out "$T_TMP/cap3"
has "redirect to the sign-in page reported" "$T_TMP/cap3/INDEX.md" "landed on /login.html"
printf '{"routes":[{"id":"acct","path":"/login.html","states":["default"],"account":"owner"}]}' >"$T_TMP/r5.json"
check_rc "signed-in route showing a sign-in form (no redirect) is a problem" 1 "$BR" capture --routes "$T_TMP/r5.json" --base "$BASE" --auth "$T_TMP/badauth" --widths 1440 --themes light --out "$T_TMP/cap5"
has "sign-in form reported" "$T_TMP/cap5/INDEX.md" "shows a sign-in form"
printf '{"routes":[{"id":"acct","path":"/login.html","states":["default"],"account":"owner","login_form_ok":true}]}' >"$T_TMP/r6.json"
check_rc "login_form_ok opts a route out" 0 "$BR" capture --routes "$T_TMP/r6.json" --base "$BASE" --auth "$T_TMP/badauth" --widths 1440 --themes light --out "$T_TMP/cap6"
printf '{"routes":[{"id":"detail","path":"/items/{id}","from":{"page":"/","linkPattern":"^/items/"}}]}' >"$T_TMP/r3.json"
check_rc "unresolvable route (skipped, nothing captured) is a problem" 1 "$BR" capture --routes "$T_TMP/r3.json" --base "$BASE" --widths 390 --themes light --out "$T_TMP/cap4"
has "skip reported" "$T_TMP/cap4/INDEX.md" "skipped"
done_t
