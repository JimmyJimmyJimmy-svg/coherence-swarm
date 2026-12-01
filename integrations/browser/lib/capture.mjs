// capture — screenshot every route x state x width x theme from a route list, for design review and for "what does
// every screen look like right now". Read-only by intent: requests that change data are logged (and blocked with
// --block-mutations). Per shot it measures sideways overflow and, when a route names one, whether the primary action
// is in the first viewport.
//
//   organism browser capture --routes routes.json [--base URL] [--out DIR] [--widths 1440,768,390]
//                            [--themes light,dark] [--auth DIR] [--only id,id] [--block-mutations] [--timeout MS]
//
// Route list format: integrations/browser/templates/routes.example.json (documented in docs/BROWSER.md).
// --auth DIR holds Playwright storage-state files <account>.json for signed-in routes (make one with
// `organism browser flow login.json --save-storage DIR/<account>.json`). Storage states are secrets: keep them out of
// git and out of any release.
// Writes DIR/<id>__<state>__<width>__<theme>.png, DIR/capture.jsonl (one line per shot) and DIR/INDEX.md.
// Exit 0 = every shot ok and no overflow / missing action / redirect / skip; 1 = problems (also: nothing captured);
// 2 = usage; 5 = Chromium not installed. A route that lands on a different path than it asked for (e.g. a sign-in page
// because the saved session expired) is a problem unless the route sets "redirect_ok": true. A signed-in route that
// shows a visible password field (a sign-in form) is a problem too, unless the route sets "login_form_ok": true.
import fs from "node:fs";
import path from "node:path";
import { parseArgs, viewports, themes, withBrowser, outDir, readJson, nowIso, usageError, navTimeout } from "./common.mjs";
import { runSteps, validateSteps } from "./steps.mjs";

const ID_RE = /^[a-z0-9][a-z0-9-_]*$/i;

export function loadRoutes(file) {
  const spec = readJson(file, "route list");
  const routes = Array.isArray(spec) ? spec : spec.routes;
  if (!Array.isArray(routes) || !routes.length) usageError(`${file}: needs a non-empty "routes" list`);
  const ids = new Set();
  routes.forEach((r, i) => {
    const w = `${file} routes[${i}]`;
    if (!r || typeof r.id !== "string" || !ID_RE.test(r.id)) usageError(`${w}: "id" must match ${ID_RE}`);
    if (ids.has(r.id)) usageError(`${w}: duplicate id ${r.id}`); ids.add(r.id);
    if (typeof r.path !== "string") usageError(`${w}: "path" is required`);
    if (r.states !== undefined && (!Array.isArray(r.states) || r.states.some((s) => typeof s !== "string" || !ID_RE.test(s)))) usageError(`${w}: "states" must be a list of names`);
    if (r.cta !== undefined) { try { new RegExp(r.cta); } catch { usageError(`${w}: "cta" is not a valid regex`); } }
    validateSteps(r.open, `${w}.open`);
    for (const [s, st] of Object.entries(r.stateSteps || {})) validateSteps(st, `${w}.stateSteps.${s}`);
    if (r.from && (typeof r.from.page !== "string" || typeof r.from.linkPattern !== "string")) usageError(`${w}: "from" needs page and linkPattern`);
  });
  return { base: Array.isArray(spec) ? undefined : spec.base, routes };
}

async function resolvePath(page, base, r, cache) {
  if (!/\{[a-zA-Z]+\}/.test(r.path)) return r.path;
  if (!r.from) return null;
  if (cache.has(r.id)) return cache.get(r.id);
  await page.goto(base + r.from.page, { waitUntil: "load", timeout: TIMEOUT });
  await page.waitForLoadState("networkidle", { timeout: 8000 }).catch(() => {});
  const re = new RegExp(r.from.linkPattern);
  const hrefs = await page.locator("a[href]").evaluateAll((as) => as.map((a) => a.getAttribute("href") || ""));
  const hit = hrefs.map((h) => h.split("#")[0]).find((h) => re.test(h.split("?")[0])) || null;
  cache.set(r.id, hit);
  return hit;
}

export async function run(argv) {
  const { flags, opts } = parseArgs(argv, { flags: ["block-mutations"], opts: ["routes", "base", "out", "widths", "themes", "auth", "only", "timeout"] });
  const TIMEOUT = navTimeout(opts.timeout);
  if (!opts.routes) usageError("capture needs --routes FILE (see templates/routes.example.json)");
  const spec = loadRoutes(opts.routes);
  const base = (opts.base || spec.base || "").replace(/\/+$/, "");
  if (!/^https?:\/\//.test(base)) usageError("capture needs a base URL (--base or \"base\" in the route list)");
  const only = (opts.only || "").split(",").filter(Boolean);
  const unknown = only.filter((id) => !spec.routes.some((r) => r.id === id));
  if (unknown.length) usageError(`--only names unknown route id(s): ${unknown.join(", ")}`);
  const routes = spec.routes.filter((r) => !only.length || only.includes(r.id));
  const out = outDir(opts.out, "browser-capture");
  const VPS = viewports(opts.widths, "1440,768,390"), THEMES = themes(opts.themes, "light,dark");
  const LOG = path.join(out, "capture.jsonl");
  fs.writeFileSync(LOG, "");
  const log = (rec) => fs.appendFileSync(LOG, JSON.stringify({ t: nowIso(), ...rec }) + "\n");
  const recs = [];
  const accounts = [...new Set(routes.map((r) => r.account || "public"))];
  for (const a of accounts) if (a !== "public") {
    if (!opts.auth) usageError(`route account "${a}" needs --auth DIR with ${a}.json`);
    if (!fs.existsSync(path.join(opts.auth, `${a}.json`))) usageError(`missing storage state ${path.join(opts.auth, a + ".json")}`);
  }
  await withBrowser(async (browser) => {
    for (const theme of THEMES) for (const v of VPS) for (const account of accounts) {
      const list = routes.filter((r) => (r.account || "public") === account);
      const ctx = await browser.newContext({ viewport: { width: v.w, height: v.h }, isMobile: v.mobile, hasTouch: v.mobile, colorScheme: theme,
        storageState: account === "public" ? undefined : path.join(opts.auth, `${account}.json`) });
      const page = await ctx.newPage();
      const mutating = [];
      await page.route("**/*", async (route) => {
        const q = route.request();
        if (!["GET", "HEAD", "OPTIONS"].includes(q.method())) {
          mutating.push(`${q.method()} ${new URL(q.url()).pathname}`);
          if (flags["block-mutations"]) return route.abort();
        }
        if (page.__holdData && (q.resourceType() === "fetch" || q.resourceType() === "xhr")) await new Promise((r) => setTimeout(r, 8000));
        return route.continue().catch(() => {});
      });
      const cache = new Map();
      for (const r of list) for (const state of r.states || ["default"]) {
        const file = `${r.id}__${state}__${v.w}__${theme}.png`;
        const rec = { file, route: r.id, state, width: v.w, theme, account };
        try {
          let p;
          if (r.statePaths && r.statePaths[state]) p = r.statePaths[state];
          else if (state === "error") p = r.errorPath || r.path.replace(/\{[a-zA-Z]+\}/g, "does-not-exist");
          else p = await resolvePath(page, base, r, cache);
          if (!p) { rec.status = "skipped"; rec.note = "could not resolve a concrete path (add \"from\")"; log(rec); recs.push(rec); continue; }
          mutating.length = 0;
          const url = /^https?:\/\//.test(p) ? p : base + p;
          if (state === "loading") {
            // hold client data requests so whatever the page shows while waiting is visible
            page.__holdData = true;
            await page.goto(url, { waitUntil: "domcontentloaded", timeout: TIMEOUT });
            await page.waitForTimeout(1200);
          } else {
            const res = await page.goto(url, { waitUntil: "load", timeout: TIMEOUT });
            rec.http = res ? res.status() : null;
            await page.waitForLoadState("networkidle", { timeout: 15000 }).catch(() => {});
            await runSteps(page, [...(r.open || []), ...((r.stateSteps || {})[state] || [])], { base, runId: "capture", timeout: 10000, watchers: [], shot: async () => "" });
            await page.mouse.move(v.w - 2, v.h - 2); // park the pointer: no hover state on whatever sits under it
            await page.waitForTimeout(400);
          }
          rec.url = new URL(page.url()).pathname;
          const want = new URL(url).pathname;
          if (rec.url !== want && !r.redirect_ok) rec.redirected_from = want;
          // a signed-in route that shows a password box is a sign-in page: the saved session expired or is invalid
          if (rec.account !== "public" && !r.redirect_ok && !r.login_form_ok && await page.locator("input[type=password]:visible").count().catch(() => 0)) rec.login_form = true;
          // sideways overflow of the document AND of the main inner scroller (app shells scroll inside <main>)
          const m = await page.evaluate((scrollerSel) => {
            const doc = document.documentElement;
            const sc = (scrollerSel && document.querySelector(scrollerSel)) || [...document.querySelectorAll("main, [role=main], body *")].find((e) => {
              const cs = getComputedStyle(e); return /(auto|scroll)/.test(cs.overflowY) && e.scrollHeight > e.clientHeight + 2 && e.clientHeight > innerHeight * 0.5; }) || null;
            const edge = (sc ? sc.getBoundingClientRect().right : innerWidth) + 1;
            const inScroller = (e) => { for (let a = e.parentElement; a && a !== sc; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if (/(auto|scroll|hidden|clip)/.test(o)) return true; } return false; };
            const wide = [];
            for (const e of (sc || document.body).querySelectorAll("*")) {
              const r = e.getBoundingClientRect();
              if (r.width > 0 && r.right > edge && !inScroller(e)) { wide.push(`${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""} +${Math.round(r.right - edge + 1)}px`); if (wide.length >= 5) break; }
            }
            const overlay = [...document.querySelectorAll('[role="dialog"],[role="menu"],[role="listbox"],[aria-modal="true"]')].some((e) => e.getBoundingClientRect().height > 0);
            return { overflow: Math.max(doc.scrollWidth - doc.clientWidth, sc ? sc.scrollWidth - sc.clientWidth : 0), wide, hidden: sc && !overlay ? Math.max(0, sc.scrollHeight - sc.clientHeight) : 0 };
          }, r.scroller || null);
          rec.overflow_px = m.overflow; if (m.wide.length) rec.wide = m.wide;
          if (r.cta && state !== "error" && state !== "loading") {
            const re = new RegExp(r.cta, "i");
            const box = await page.getByRole("link", { name: re }).or(page.getByRole("button", { name: re })).first().boundingBox().catch(() => null);
            rec.cta_in_first_view = !!box && box.y >= 0 && box.y + box.height <= v.h;
          }
          // an app shell that scrolls inside an element: grow the viewport by the hidden height (cap 8000) for the shot
          if (state !== "loading" && m.hidden > 0) { await page.setViewportSize({ width: v.w, height: Math.min(v.h + m.hidden, 8000) }); await page.waitForTimeout(250); rec.content_height = Math.min(v.h + m.hidden, 8000); }
          await page.screenshot({ path: path.join(out, file), fullPage: true, animations: "disabled", timeout: 30000 });
          if (m.hidden > 0) await page.setViewportSize({ width: v.w, height: v.h });
          if (mutating.length) rec.mutating_requests = [...mutating];
          rec.status = "ok";
        } catch (e) {
          rec.status = "failed"; rec.error = String(e.message || e).split("\n")[0].slice(0, 300);
        } finally { page.__holdData = false; }
        log(rec); recs.push(rec);
      }
      await ctx.close();
    }
  });
  // problems: failed shots, HTTP >= 400 on non-error states, sideways overflow, primary action not in first view
  const problems = [];
  for (const r of recs) {
    const id = `${r.route}/${r.state}@${r.width} ${r.theme}`;
    if (r.status === "failed") problems.push(`${id}: ${r.error}`);
    if (r.status === "skipped") problems.push(`${id}: skipped (${r.note})`);
    if (r.login_form) problems.push(`${id}: signed-in route ${r.url} shows a sign-in form (saved sign-in expired or invalid?); sign in again, or set "login_form_ok": true on the route if the page really has a password field`);
    if (r.redirected_from) problems.push(`${id}: asked for ${r.redirected_from} but landed on ${r.url}${r.account !== "public" ? " (saved sign-in expired or invalid?)" : ""}; set \"redirect_ok\": true on the route if this is intended`);
    if (r.status === "ok" && r.state !== "error" && r.http >= 400) problems.push(`${id}: HTTP ${r.http}`);
    if (r.overflow_px > 1) problems.push(`${id}: scrolls sideways by ${r.overflow_px}px${r.wide ? " (" + r.wide.join(", ") + ")" : ""}`);
    if (r.cta_in_first_view === false) problems.push(`${id}: primary action not in the first viewport`);
    if (r.mutating_requests) problems.push(`${id}: page sent data-changing request(s) during capture: ${r.mutating_requests.join(", ")}${flags["block-mutations"] ? " (blocked)" : ""}`);
  }
  if (!recs.some((r) => r.status === "ok")) problems.push("nothing captured");
  const ok = recs.filter((r) => r.status === "ok").length, skipped = recs.filter((r) => r.status === "skipped").length;
  fs.writeFileSync(path.join(out, "INDEX.md"), [`# browser capture: ${problems.length ? "PROBLEMS" : "OK"} (${ok} shots ok, ${skipped} skipped, ${recs.length - ok - skipped} failed)`, "",
    `Base ${base}; widths ${VPS.map((v) => v.w).join(", ")}; themes ${THEMES.join(", ")}. File name: <route>__<state>__<width>__<theme>.png`, "",
    ...(problems.length ? ["## Problems", "", ...problems.map((p) => `- ${p}`), ""] : []),
    "## Shots", "", "| route | state | width | theme | status | file |", "|---|---|---|---|---|---|",
    ...recs.map((r) => `| ${r.route} | ${r.state} | ${r.width} | ${r.theme} | ${r.status}${r.note ? " (" + r.note + ")" : ""} | ${r.status === "ok" ? r.file : "-"} |`), ""].join("\n"));
  console.log(`browser capture: ${ok} shot(s) ok, ${skipped} skipped, ${recs.length - ok - skipped} failed, ${problems.length} problem(s); ${path.join(out, "INDEX.md")}`);
  return problems.length || ok === 0 ? 1 : 0;
}
