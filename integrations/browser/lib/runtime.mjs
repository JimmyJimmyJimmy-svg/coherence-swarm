// runtime — load pages in a real browser and report what broke while they ran: script errors, console errors,
// failed requests, HTTP errors and framework error screens. A page can return HTTP 200 and still be a blank screen
// with an uncaught exception; `curl` cannot see that.
//
//   organism browser runtime [--out DIR] [--base URL] [--wait MS] [--allow-console REGEX] [--fail-on-console]
//                            [--error-text REGEX] [--timeout MS] URL|PATH ...
//
// Writes DIR/runtime.json and DIR/RUNTIME.md (and a screenshot per page). Exit 0 PASS, 1 FAIL, 2 usage / nothing
// loaded, 5 Chromium not installed. FAIL = HTTP >= 400, an uncaught script error, an error-screen text, a failed
// same-origin request, or (with --fail-on-console) a console error not matched by --allow-console.
import fs from "node:fs";
import path from "node:path";
import { parseArgs, withBrowser, outDir, writeJson, slug, nowIso, joinUrl, usageError, navTimeout } from "./common.mjs";

// Text that framework error screens show (Next.js, React, Vite, Rails, Django, PHP, generic). Extend with --error-text.
const ERROR_TEXT = "Application error|client-side exception|server-side exception|Unhandled Runtime Error|Internal Server Error|Traceback \\(most recent call last\\)|Fatal error:|\\[plugin:vite|Something went wrong";

export async function run(argv) {
  const { flags, opts, rest } = parseArgs(argv, { flags: ["fail-on-console"], opts: ["out", "base", "wait", "allow-console", "error-text", "timeout"] });
  const TIMEOUT = navTimeout(opts.timeout);
  if (!rest.length) usageError("runtime needs at least one URL or PATH (with --base)");
  const urls = rest.map((u) => joinUrl(opts.base, u));
  const out = outDir(opts.out, "browser-runtime");
  const waitMs = Number(opts.wait ?? 1500);
  const allow = opts["allow-console"] ? new RegExp(opts["allow-console"], "i") : null;
  const errRe = new RegExp(ERROR_TEXT + (opts["error-text"] ? "|" + opts["error-text"] : ""), "i");
  const pages = []; let loaded = 0;
  await withBrowser(async (browser) => {
    for (const url of urls) {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
      const page = await ctx.newPage();
      const r = { url, http: null, title: null, console_errors: [], console_warnings: [], page_errors: [], failed_requests: [], http_errors: [], error_text: null, problems: [] };
      const origin = (() => { try { return new URL(url).origin; } catch { return null; } })();
      page.on("console", (m) => {
        const t = m.text().slice(0, 300);
        if (m.type() === "error") r.console_errors.push(t); else if (m.type() === "warning") r.console_warnings.push(t);
      });
      page.on("pageerror", (e) => r.page_errors.push(String(e.message).split("\n")[0].slice(0, 300)));
      page.on("requestfailed", (q) => { const f = q.failure()?.errorText || "failed"; if (!/ERR_ABORTED/.test(f)) r.failed_requests.push(`${q.method()} ${q.url().slice(0, 200)} (${f})`); });
      page.on("response", (s) => { if (s.status() >= 400 && s.url() !== url) r.http_errors.push(`${s.status()} ${s.request().method()} ${s.url().slice(0, 200)}`); });
      try {
        const res = await page.goto(url, { waitUntil: "load", timeout: TIMEOUT });
        loaded++;
        r.http = res ? res.status() : null;
        await page.waitForLoadState("networkidle", { timeout: 10000 }).catch(() => {});
        await page.waitForTimeout(waitMs);
        r.title = await page.title();
        const body = await page.evaluate(() => document.body ? document.body.innerText : "");
        const m = body.match(errRe); if (m) r.error_text = m[0];
        if (!body.trim()) r.problems.push("blank page (no visible text)");
        await page.screenshot({ path: path.join(out, `${slug(url)}.png`) });
      } catch (e) { r.problems.push("could not load: " + String(e.message).split("\n")[0]); }
      await ctx.close();
      if (r.http !== null && r.http >= 400) r.problems.push(`HTTP ${r.http}`);
      if (r.page_errors.length) r.problems.push(`${r.page_errors.length} uncaught script error(s)`);
      if (r.error_text) r.problems.push(`error screen text: "${r.error_text}"`);
      const sameOrigin = (s) => origin && s.includes(origin);
      const failedLocal = r.failed_requests.filter(sameOrigin), httpLocal = r.http_errors.filter(sameOrigin);
      if (failedLocal.length) r.problems.push(`${failedLocal.length} failed same-origin request(s)`);
      if (httpLocal.length) r.problems.push(`${httpLocal.length} same-origin request(s) answered >= 400`);
      const consoleBad = r.console_errors.filter((t) => !allow || !allow.test(t));
      if (flags["fail-on-console"] && consoleBad.length) r.problems.push(`${consoleBad.length} console error(s)`);
      r.pass = r.problems.length === 0;
      pages.push(r);
    }
  });
  const fail = pages.filter((p) => !p.pass).length;
  const verdict = fail ? "FAIL" : "PASS";
  writeJson(path.join(out, "runtime.json"), { tool: "organism browser runtime", generated_at: nowIso(), verdict, pages });
  const md = [`# browser runtime: ${verdict} (${fail} of ${pages.length} page(s) failed)`, ""];
  for (const p of pages) {
    md.push(`## ${p.url}`, "", `- HTTP ${p.http ?? "-"}; title: ${p.title ?? "-"}`, `- verdict: ${p.pass ? "PASS" : "FAIL: " + p.problems.join("; ")}`);
    for (const [k, label] of [["page_errors", "script errors"], ["console_errors", "console errors"], ["failed_requests", "failed requests"], ["http_errors", "HTTP errors"]])
      if (p[k].length) md.push(`- ${label}:`, ...p[k].slice(0, 10).map((x) => `  - ${x}`));
    md.push("");
  }
  fs.writeFileSync(path.join(out, "RUNTIME.md"), md.join("\n"));
  console.log(`browser runtime: ${verdict} — ${pages.length} page(s), ${fail} failed; ${path.join(out, "RUNTIME.md")}`);
  return loaded === 0 ? 2 : fail ? 1 : 0;
}
