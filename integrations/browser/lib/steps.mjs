// steps.mjs — the small step language shared by `capture` (route "open" steps) and `flow`.
// A step is one object with one action key. Values may contain ${env:NAME} (read from the environment at run time,
// so passwords never sit in route or flow files) and ${run:id} (a per-run unique id, for test emails etc.).
//
//   {"goto": "/path"}                         {"click": {"role": "button", "name": "Send"}}   {"click": "css=.x"}
//   {"fill": {"label": "Email", "value": "a@b.c"}}   (or "placeholder" / "selector" instead of "label")
//   {"select": {"label": "Plan", "value": "pro"}}    {"check": {"label": "I agree"}}
//   {"press": "Enter"}   {"hover": {"role": "link", "name": "Products"}}   {"wait": 500}   {"scroll": "bottom"}
//   {"expect_text": "Thanks"}   {"expect_no_text": "error"}   {"expect_url": "/thanks"}   (regex, matched on path+query)
//   {"expect_visible": {"role": "heading", "name": "Done"}}   {"screenshot": "after-submit"}
//   {"expect_request": {"url": "/api/signup", "method": "POST", "body_has": ["email", "utm_source"],
//                       "body_equals": {"utm_source": "newsletter"}, "status": 200}}
//     (expect_request must come BEFORE the step that triggers the request; it arms a watcher and the next
//      "await_requests" or the end of the flow checks it)
//   {"await_requests": 10000}                 wait up to N ms for every armed expect_request
import { usageError } from "./common.mjs";

export const ACTIONS = ["goto", "click", "fill", "select", "check", "press", "hover", "wait", "scroll", "expect_text", "expect_no_text",
  "expect_url", "expect_visible", "screenshot", "expect_request", "await_requests"];

export function substitute(v, ctx) {
  if (typeof v === "string") return v.replace(/\$\{(env|run):([A-Za-z0-9_]*)\}/g, (_, kind, name) => {
    if (kind === "run") return ctx.runId;
    if (!(name in process.env)) throw new Error(`\${env:${name}} is not set in the environment`);
    if (ctx.secrets) ctx.secrets.add(process.env[name]); // every value read from the environment is masked in reports
    return process.env[name];
  });
  if (Array.isArray(v)) return v.map((x) => substitute(x, ctx));
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, substitute(x, ctx)]));
  return v;
}

export function validateSteps(steps, where) {
  if (steps === undefined) return;
  if (!Array.isArray(steps)) usageError(`${where}: steps must be a list`);
  steps.forEach((s, i) => {
    const keys = s && typeof s === "object" ? Object.keys(s).filter((k) => k !== "note" && k !== "optional") : [];
    if (keys.length !== 1 || !ACTIONS.includes(keys[0])) usageError(`${where}[${i}]: each step needs exactly one action of ${ACTIONS.join(", ")} (got ${JSON.stringify(s)})`);
    if (keys[0] === "expect_request") {
      const a = s.expect_request;
      if (!a || typeof a.url !== "string" || !a.url) usageError(`${where}[${i}]: expect_request needs "url" (a regex string)`);
      try { new RegExp(a.url); } catch { usageError(`${where}[${i}]: expect_request "url" is not a valid regex`); }
      if (a.body_has !== undefined && !Array.isArray(a.body_has)) usageError(`${where}[${i}]: expect_request "body_has" must be a list`);
    }
  });
}

// target -> Playwright locator. Accepts "css=..." / "text=..." strings or {role,name,exact,nth} / {label} / {placeholder}
// / {selector} / {text} objects.
export function locate(page, t) {
  if (typeof t === "string") return page.locator(t);
  let loc;
  if (t.role) loc = page.getByRole(t.role, { name: t.name, exact: t.exact });
  else if (t.label) loc = page.getByLabel(t.label, { exact: t.exact });
  else if (t.placeholder) loc = page.getByPlaceholder(t.placeholder, { exact: t.exact });
  else if (t.text) loc = page.getByText(t.text, { exact: t.exact });
  else if (t.selector) loc = page.locator(t.selector);
  else throw new Error(`cannot locate ${JSON.stringify(t)} (use role/name, label, placeholder, text or selector)`);
  return loc.nth(t.nth ?? 0);
}

const reOf = (s) => new RegExp(s);
const getPath = (obj, dotted) => dotted.split(".").reduce((o, k) => (o && typeof o === "object" ? o[k] : undefined), obj);

function parseBody(req) {
  const raw = req.postData();
  if (raw == null) return { raw: null, json: null };
  try { return { raw, json: JSON.parse(raw) }; } catch { /* form-encoded? */ }
  try { return { raw, json: Object.fromEntries(new URLSearchParams(raw)) }; } catch { return { raw, json: null }; }
}

// runSteps(page, steps, ctx) -> list of {i, action, ok, detail}. Throws on the first failed step unless step.optional.
// Request bodies and URLs kept in reports lose the values of credential-like fields (passwords, tokens, cookies,
// auth headers, keys, sessions), whatever the flow file says; headers are never stored.
const SENSITIVE = /pass(word|wd)?|secret|token|cookie|auth|api[-_]?key|session|credential|otp|pin$|cvc|cvv|card/i;
export function redactBody(x, k = "") {
  if (k && SENSITIVE.test(k) && x !== null && x !== undefined && x !== "") return "***";
  if (Array.isArray(x)) return x.map((v) => redactBody(v));
  if (x && typeof x === "object") return Object.fromEntries(Object.entries(x).map(([kk, v]) => [kk, redactBody(v, kk)]));
  if (typeof x === "string" && !k) return x.replace(/([^&=?\s]+)=([^&\s]*)/g, (m, kk, v) => (SENSITIVE.test(decodeURIComponent(kk)) && v ? `${kk}=***` : m));
  return x;
}
export function redactUrl(u) { try { const x = new URL(u); for (const k of [...x.searchParams.keys()]) if (SENSITIVE.test(k)) x.searchParams.set(k, "***"); return x.toString(); } catch { return u; } }

// ctx = {base, runId, shot(name) -> path, watchers: [], timeout}
export async function runSteps(page, steps, ctx) {
  const results = [];
  for (let i = 0; i < (steps || []).length; i++) {
    const raw = steps[i], action = Object.keys(raw).find((k) => ACTIONS.includes(k));
    const arg = substitute(raw[action], ctx), t0 = Date.now();
    const rec = { i, action, ok: true, detail: "" };
    try {
      switch (action) {
        case "goto": { const res = await page.goto(/^[a-z]+:\/\//i.test(arg) ? arg : ctx.base.replace(/\/+$/, "") + arg, { waitUntil: "load", timeout: ctx.timeout });
          await page.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {});
          rec.detail = `HTTP ${res ? res.status() : "-"}`; if (res && res.status() >= 400) throw new Error(rec.detail); break; }
        case "click": await locate(page, arg).click({ timeout: ctx.timeout }); break;
        case "hover": await locate(page, arg).hover({ timeout: ctx.timeout }); break;
        case "fill": if (arg.secret && ctx.secrets) ctx.secrets.add(String(arg.value ?? "")); await locate(page, arg).fill(String(arg.value ?? ""), { timeout: ctx.timeout }); rec.detail = arg.secret ? "(secret)" : ""; break;
        case "select": await locate(page, arg).selectOption(String(arg.value), { timeout: ctx.timeout }); break;
        case "check": await locate(page, arg).check({ timeout: ctx.timeout }); break;
        case "press": await page.keyboard.press(String(arg)); break;
        case "wait": await page.waitForTimeout(Number(arg)); break;
        case "scroll": await page.evaluate((to) => window.scrollTo(0, to === "bottom" ? document.body.scrollHeight : to === "top" ? 0 : Number(to)), arg); await page.waitForTimeout(300); break;
        case "expect_text": await page.getByText(reOf(arg)).first().waitFor({ state: "visible", timeout: ctx.timeout }); break;
        case "expect_no_text": { await page.waitForTimeout(300); const n = await page.getByText(reOf(arg)).count(); if (n) throw new Error(`found ${n} match(es) for /${arg}/`); break; }
        case "expect_url": { const deadline = Date.now() + ctx.timeout; let p;
          for (;;) { const u = new URL(page.url()); p = u.pathname + u.search; if (reOf(arg).test(p)) break; if (Date.now() > deadline) throw new Error(`url is ${p}, expected /${arg}/`); await page.waitForTimeout(200); }
          rec.detail = p; break; }
        case "expect_visible": await locate(page, arg).waitFor({ state: "visible", timeout: ctx.timeout }); break;
        case "screenshot": rec.detail = await ctx.shot(String(arg)); break;
        case "expect_request": {
          const w = { spec: arg, seen: null, problems: [] };
          w.promise = page.waitForRequest((q) => reOf(arg.url).test(q.url()) && (!arg.method || q.method() === arg.method.toUpperCase()), { timeout: arg.timeout ?? 30000 })
            .then(async (q) => {
              const body = parseBody(q);
              w.seen = { method: q.method(), url: redactUrl(q.url()), body: redactBody(body.json ?? body.raw) }; // stored copy only: checks below use the real body
              for (const k of arg.body_has || []) if (body.json == null || getPath(body.json, k) === undefined || getPath(body.json, k) === null || getPath(body.json, k) === "") w.problems.push(`body has no value at '${k}'`);
              for (const [k, v] of Object.entries(arg.body_equals || {})) if (body.json == null || JSON.stringify(getPath(body.json, k)) !== JSON.stringify(v)) w.problems.push(`body '${k}' is ${JSON.stringify(body.json == null ? undefined : getPath(body.json, k))}, expected ${JSON.stringify(v)}`);
              if (arg.status !== undefined) { const res = await q.response().catch(() => null); const st = res ? res.status() : null; w.seen.status = st; if (st !== arg.status) w.problems.push(`response status ${st}, expected ${arg.status}`); }
            }, () => { w.problems.push(`no ${arg.method || ""} request matching /${arg.url}/ was sent`); });
          ctx.watchers.push(w); rec.detail = `armed: ${arg.method || "ANY"} matching "${arg.url}"`; break; }
        case "await_requests": await checkWatchers(ctx, Number(arg) || 10000, rec); break;
      }
    } catch (e) {
      rec.ok = false; rec.detail = String(e.message || e).split("\n")[0].slice(0, 300);
    }
    rec.ms = Date.now() - t0;
    results.push(rec);
    if (!rec.ok && !raw.optional) { const err = new Error(`step ${i} (${action}) failed: ${rec.detail}`); err.results = results; throw err; }
  }
  return results;
}

export async function checkWatchers(ctx, ms, rec) {
  const pending = ctx.watchers.filter((w) => !w.checked);
  await Promise.race([Promise.all(pending.map((w) => w.promise)), new Promise((r) => setTimeout(r, ms))]);
  const problems = [];
  for (const w of pending) {
    w.checked = true;
    if (!w.seen && !w.problems.length) w.problems.push(`no request matching /${w.spec.url}/ within ${ms} ms`);
    problems.push(...w.problems);
  }
  if (rec) rec.detail = `${pending.length} request check(s)`;
  if (problems.length) throw new Error(problems.join("; "));
}
