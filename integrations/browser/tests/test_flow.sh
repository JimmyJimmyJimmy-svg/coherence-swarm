#!/usr/bin/env bash
# flow: request-body checks, --after server-side hook, sign-in with a saved state.
source "$(dirname "$0")/lib.sh"
need_browser; start_fixture
echo "== flow"
check_rc "signup flow passes" 0 "$BR" flow "$B_MOD/templates/flow.example.json" --base "$BASE" --out "$T_TMP/flow"
has "request check recorded" "$T_TMP/flow/signup/FLOW.md" "ok POST matching"
has "data-changing request logged" "$T_TMP/flow/signup/FLOW.md" "POST .*/api/signup -> 200"
node -e 'const fs=require("fs");const d=JSON.parse(fs.readFileSync(process.argv[1]));d.steps[0].goto+="&bug=nested";fs.writeFileSync(process.argv[2],JSON.stringify(d));' "$B_MOD/templates/flow.example.json" "$T_TMP/bug.json"
check_rc "nested-body bug is caught" 1 "$BR" flow "$T_TMP/bug.json" --base "$BASE" --out "$T_TMP/flowbug"
has "missing top-level field named" "$T_TMP/flowbug/signup/FLOW.md" "no value at 'utm_source'"
ls "$T_TMP/flowbug/signup/"*FAILED.png >/dev/null 2>&1 && pass "screenshot at the failing step" || failt "no failure screenshot"
check_rc "--after runs and its exit code counts" 1 "$BR" flow "$B_MOD/templates/flow.example.json" --base "$BASE" --out "$T_TMP/after" --after 'test -n "$FLOW_RUN_ID" && test -f "$FLOW_REPORT" && exit 3'
has "--after output recorded" "$T_TMP/after/signup/FLOW.md" "exit 3"
check_rc "--after server-side check (submission stored with attribution)" 0 "$BR" flow "$B_MOD/templates/flow.example.json" --base "$BASE" --out "$T_TMP/after2" \
  --after "node -e \"require('http').get('$BASE/api/submissions',r=>{let b='';r.on('data',c=>b+=c);r.on('end',()=>{const s=JSON.parse(b).find(x=>x.email.includes(process.env.FLOW_RUN_ID));process.exit(s&&s.utm_source==='newsletter'?0:1)})})\""
check_rc "missing env var in a flow fails clearly" 1 env -u FIXTURE_PASSWORD "$BR" flow "$B_MOD/templates/login.example.json" --base "$BASE" --out "$T_TMP/noenv"
has "env var named" "$T_TMP/noenv/login/FLOW.md" "FIXTURE_PASSWORD"
check_rc "login flow saves a signed-in state" 0 env FIXTURE_PASSWORD=fixture-password "$BR" flow "$B_MOD/templates/login.example.json" --base "$BASE" --out "$T_TMP/login" --save-storage "$T_TMP/auth/owner.json"
[[ "$(stat -c %a "$T_TMP/auth/owner.json" 2>/dev/null)" == 600 ]] && pass "storage state is mode 600" || failt "storage state mode not 600"
hasnt "password not in the flow report" "$T_TMP/login/login/flow.json" "fixture-password"
echo "== secrets in request bodies are masked (checker finding 2)"
node -e 'const fs=require("fs");const d=JSON.parse(fs.readFileSync(process.argv[1]));d.name="login2";d.steps.splice(2,0,{expect_request:{url:"/api/login$",method:"POST",body_has:["password"],status:200}});d.steps.push({await_requests:5000});fs.writeFileSync(process.argv[2],JSON.stringify(d));' "$B_MOD/templates/login.example.json" "$T_TMP/login2.json"
check_rc "login flow with a request check passes" 0 env FIXTURE_PASSWORD=fixture-password "$BR" flow "$T_TMP/login2.json" --base "$BASE" --out "$T_TMP/l2"
hasnt "password not in flow.json" "$T_TMP/l2/login2/flow.json" "fixture-password"
hasnt "password not in FLOW.md" "$T_TMP/l2/login2/FLOW.md" "fixture-password"
node -e 'const fs=require("fs");const d=JSON.parse(fs.readFileSync(process.argv[1]));d.name="login4";for(const st of d.steps){const f=st.fill;if(f&&/env:/.test(String(f.value))){f.value="fixture-password";delete f.secret;}}fs.writeFileSync(process.argv[2],JSON.stringify(d));' "$T_TMP/login2.json" "$T_TMP/login4.json"
check_rc "flow with a literal, unmarked password passes" 0 "$BR" flow "$T_TMP/login4.json" --base "$BASE" --out "$T_TMP/l4"
hasnt "credential-named body field redacted even when not marked secret" "$T_TMP/l4/login4/flow.json" "fixture-password\""
has "redacted value shown as ***" "$T_TMP/l4/login4/flow.json" "\"password\": \"\*\*\*\""
has "body field shown masked" "$T_TMP/l2/login2/flow.json" '"password": "\*\*\*"'
echo "== storage state only after --after passes (checker finding 13)"
check_rc "flow with a failing --after" 1 env FIXTURE_PASSWORD=fixture-password "$BR" flow "$B_MOD/templates/login.example.json" --base "$BASE" --out "$T_TMP/l3" --save-storage "$T_TMP/auth3/owner.json" --after "exit 1"
[[ ! -e "$T_TMP/auth3/owner.json" ]] && pass "no storage state written" || failt "storage state written although the flow failed"
done_t
