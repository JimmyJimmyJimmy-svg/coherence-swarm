// flow — drive a real user journey in a real browser (open a page, fill the form, press the button, land on the next
// page) and check what actually happened, including the exact request body the page sent. Calling the API directly
// with a hand-written payload cannot catch a form that sends its fields in a different shape than the server reads;
// this does.
//
//   organism browser flow FLOW.json [FLOW.json ...] [--base URL] [--out DIR] [--width 1440]
//                         [--save-storage FILE] [--after "COMMAND"] [--timeout MS]
//
// Flow format: integrations/browser/templates/flow.example.json; step language in lib/steps.mjs and docs/BROWSER.md.
// --save-storage FILE   after a passing flow, save cookies + local storage (a "signed-in" state for `capture --auth`).
//                       The file is a credential: keep it out of git and out of any release.
// --after "COMMAND"     after a passing flow, run COMMAND (sh -c) to check the server side (database row, email
//                       delivery, webhook). It gets FLOW_RUN_ID (the ${run:id} value used in the flow) and
//                       FLOW_REPORT (path to flow.json). Its exit code counts.
// Writes DIR/<flow>/flow.json, FLOW.md and screenshots (named steps + one at the failing step). Every value read with
// ${env:NAME} and every "secret": true fill is replaced by *** in both reports (request bodies included). Screenshots
// show what the page showed: do not screenshot pages that display secrets.
// Exit 0 PASS, 1 FAIL, 2 usage, 5 Chromium not installed.
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import crypto from "node:crypto";
import { parseArgs, viewports, withBrowser, outDir, readJson, writeJson, nowIso, usageError, navTimeout } from "./common.mjs";
import { runSteps, validateSteps, checkWatchers, redactUrl } from "./steps.mjs";

export function loadFlow(file) {
  const f = readJson(file, "flow");
  if (!f || !Array.isArray(f.steps) || !f.steps.length) usageError(`${file}: needs a non-empty "steps" list`);
  validateSteps(f.steps, `${file} steps`);
  return f;
}

async function runOne(browser, file, flow, opts) {
  const name = flow.name || path.basename(file, ".json");
  const dir = outDir(path.join(opts.out, name.replace(/[^a-z0-9-_]+/gi, "_")), "x");
  const base = (opts.base || flow.base || "").replace(/\/+$/, "");
  if (!/^https?:\/\//.test(base) && flow.steps.some((s) => typeof s.goto === "string" && !/^https?:\/\//.test(s.goto))) usageError(`${file}: relative goto needs --base or "base"`);
  const [vp] = viewports(String(opts.width || flow.width || 1440));
  const runId = `${Date.now().toString(36)}${crypto.randomBytes(3).toString("hex")}`;
  const rep = { tool: "organism browser flow", flow: name, file, base, width: vp.w, run_id: runId, started_at: nowIso(), steps: [], requests: [], console_errors: [], page_errors: [], screenshots: [] };
  const ctx = await browser.newContext({ viewport: { width: vp.w, height: vp.h }, isMobile: vp.mobile, hasTouch: vp.mobile });
  const page = await ctx.newPage();
  page.on("console", (m) => { if (m.type() === "error") rep.console_errors.push(m.text().slice(0, 300)); });
  page.on("pageerror", (e) => rep.page_errors.push(String(e.message).split("\n")[0].slice(0, 300)));
  // log on "response" (a page that navigates right after a fetch makes Playwright report the request as aborted)
  const mutating = (q) => !["GET", "HEAD", "OPTIONS"].includes(q.method());
  page.on("response", (s) => { const q = s.request(); if (mutating(q)) rep.requests.push({ method: q.method(), url: redactUrl(q.url()).slice(0, 300), status: s.status() }); });
  page.on("requestfailed", (q) => { if (mutating(q) && !rep.requests.some((r) => r.url === redactUrl(q.url()).slice(0, 300) && r.method === q.method()))
    rep.requests.push({ method: q.method(), url: redactUrl(q.url()).slice(0, 300), status: null, failure: q.failure()?.errorText }); });
  let n = 0;
  const sctx = { base, runId, timeout: Number(opts.timeout || flow.timeout_ms || 15000), watchers: [], secrets: new Set(),
    shot: async (label) => { const p = path.join(dir, `${String(++n).padStart(2, "0")}_${label.replace(/[^a-z0-9-_]+/gi, "_")}.png`); await page.screenshot({ path: p, fullPage: true }); rep.screenshots.push(p); return p; } };
  let ok = true, error = null;
  try {
    rep.steps = await runSteps(page, flow.steps, sctx);
    if (sctx.watchers.some((w) => !w.checked)) { const rec = { i: flow.steps.length, action: "await_requests (end of flow)", ok: true, detail: "" };
      try { await checkWatchers(sctx, 10000, rec); } catch (e) { rec.ok = false; rec.detail = String(e.message); }
      rep.steps.push(rec); if (!rec.ok) { ok = false; error = rec.detail; } }
  } catch (e) {
    ok = false; error = String(e.message || e); rep.steps = e.results || rep.steps;
    await sctx.shot("FAILED").catch(() => {});
  }
  if (ok && flow.fail_on_page_errors !== false && rep.page_errors.length) { ok = false; error = `${rep.page_errors.length} uncaught script error(s): ${rep.page_errors[0]}`; }
  rep.request_checks = sctx.watchers.map((w) => ({ expect: w.spec, seen: w.seen, problems: w.problems }));
  // keep the signed-in state in memory; it is written only if the whole flow (including --after) passes
  const storage = ok && opts["save-storage"] ? await ctx.storageState() : null;
  await ctx.close();
  const secrets = [...sctx.secrets].filter((v) => v.length >= 3).sort((a, b) => b.length - a.length);
  const mask = (x) => typeof x === "string" ? secrets.reduce((t, v) => t.split(v).join("***"), x)
    : Array.isArray(x) ? x.map(mask) : x && typeof x === "object" ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, mask(v)])) : x;
  rep.finished_at = nowIso();
  if (ok && opts.after) {
    writeJson(path.join(dir, "flow.json"), mask({ ...rep, verdict: "PENDING_AFTER" }));
    const r = spawnSync("sh", ["-c", opts.after], { stdio: ["ignore", "pipe", "pipe"], encoding: "utf8", timeout: 300000,
      env: { ...process.env, FLOW_RUN_ID: runId, FLOW_REPORT: path.join(dir, "flow.json") } });
    rep.after = { command: opts.after, exit: r.status, output: ((r.stdout || "") + (r.stderr || "")).slice(-2000) };
    if (r.status !== 0) { ok = false; error = `--after command exited ${r.status}`; }
  }
  if (ok && storage) {
    const f = path.resolve(opts["save-storage"]);
    fs.mkdirSync(path.dirname(f), { recursive: true });
    fs.writeFileSync(f, JSON.stringify(storage), { mode: 0o600 }); fs.chmodSync(f, 0o600); rep.saved_storage = true;
  }
  rep.verdict = ok ? "PASS" : "FAIL"; rep.error = error;
  Object.assign(rep, mask(rep));
  writeJson(path.join(dir, "flow.json"), rep);
  const md = [`# browser flow ${name}: ${rep.verdict}`, "", `base ${base}; width ${vp.w}; run id ${runId}`, rep.error ? `\n**Failed:** ${rep.error}\n` : "", "## Steps", "",
    ...rep.steps.map((s) => `- ${s.ok ? "ok  " : "FAIL"} ${s.i} ${s.action}${s.detail ? ": " + s.detail : ""} (${s.ms ?? 0} ms)`), "",
    "## Request checks", "", ...(rep.request_checks.length ? rep.request_checks.map((c) => `- ${c.problems.length ? "FAIL" : "ok"} ${c.expect.method || "ANY"} matching "${c.expect.url}"${c.problems.length ? ": " + c.problems.join("; ") : ""}`) : ["- none"]), "",
    "## Data-changing requests the page sent", "", ...(rep.requests.length ? rep.requests.map((q) => `- ${q.method} ${q.url} -> ${q.status}`) : ["- none"]), "",
    ...(rep.after ? ["## Server-side check (--after)", "", `exit ${rep.after.exit}`, "```", rep.after.output.trim(), "```", ""] : [])];
  fs.writeFileSync(path.join(dir, "FLOW.md"), md.join("\n"));
  console.log(`browser flow ${name}: ${rep.verdict}${rep.error ? " — " + rep.error : ""}; ${path.join(dir, "FLOW.md")}`);
  return ok;
}

export async function run(argv) {
  const { opts, rest } = parseArgs(argv, { opts: ["base", "out", "width", "save-storage", "after", "timeout"] });
  if (opts.timeout !== undefined) opts.timeout = navTimeout(opts.timeout);
  if (!rest.length) usageError("flow needs at least one FLOW.json (see templates/flow.example.json)");
  if (opts["save-storage"] && rest.length > 1) usageError("--save-storage takes exactly one flow");
  const flows = rest.map((f) => [f, loadFlow(f)]);
  opts.out = outDir(opts.out, "browser-flow");
  let fails = 0;
  await withBrowser(async (browser) => { for (const [f, fl] of flows) if (!(await runOne(browser, f, fl, opts))) fails++; });
  return fails ? 1 : 0;
}
