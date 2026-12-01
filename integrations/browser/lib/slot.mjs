// slot — run browsers (and the dev servers they test) without running the box out of memory.
// Every `organism browser` command already takes a slot; use `slot run` for your own test commands (Playwright test
// suites, scripts) so they queue in the same pool, and to start a dev server only for the length of the test.
//
//   organism browser slot status
//   organism browser slot run [--server "COMMAND" --port PORT [--ready-timeout 180]] -- COMMAND [ARGS...]
//       waits for a free slot (and free memory), starts the server in its own process group if given, waits until
//       http://127.0.0.1:PORT/ answers, runs COMMAND, then stops the whole server group and frees the slot.
//       COMMAND's exit code is returned (75 = no slot in time; 70 = server never answered).
//
// Pool settings (env): BROWSER_SLOTS (default 2), BROWSER_SLOT_DIR (default <organism>/.organism/slots/browser or a
// per-user temp dir), BROWSER_MIN_FREE_MB (default 700), BROWSER_SLOT_WAIT seconds (default 1800).
// Inside `slot run`, BROWSER_SLOT_HELD=1 is set so `organism browser ...` commands in COMMAND do not take a second
// slot: one slot covers one command, however many pages it opens.
import fs from "node:fs";
import path from "node:path";
import http from "node:http";
import { spawn } from "node:child_process";
import { parseArgs, acquireSlot, releaseSlot, slotDir, memAvailableMb, usageError, onSignalCleanup } from "./common.mjs";

function status() {
  const dir = slotDir(), n = Number(process.env.BROWSER_SLOTS || 2);
  const held = fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => /^slot\d+$/.test(f)).map((f) => `${f}=pid ${fs.readFileSync(path.join(dir, f), "utf8")}`) : [];
  console.log(`slots: ${dir}  size ${n}  held ${held.length}${held.length ? " (" + held.join(", ") + ")" : ""}  memory available ${memAvailableMb() ?? "?"} MB (need ${process.env.BROWSER_MIN_FREE_MB || 700})`);
  return 0;
}

const answers = (port) => new Promise((res) => {
  const q = http.get({ host: "127.0.0.1", port, path: "/", timeout: 3000 }, (r) => { r.resume(); res(true); });
  q.on("error", () => res(false)); q.on("timeout", () => { q.destroy(); res(false); });
});

// stop a process group (the process was spawned detached, so its pid is the group id) and resolve only once the
// leader has exited: TERM, then KILL after 3 s, then wait for the exit event (bounded so a zombie cannot hang us)
function killGroup(child) {
  if (!child) return Promise.resolve();
  if (child.exitCode !== null || child.signalCode !== null) { try { process.kill(-child.pid, "SIGTERM"); } catch { /* group empty */ } return Promise.resolve(); }
  return new Promise((res) => {
    let t2 = null;
    const done = () => { clearTimeout(t); clearTimeout(t2); res(); };
    child.once("exit", done);
    try { process.kill(-child.pid, "SIGTERM"); } catch { /* gone */ }
    const t = setTimeout(() => { try { process.kill(-child.pid, "SIGKILL"); } catch { /* gone */ } t2 = setTimeout(done, 2000); }, 3000);
  });
}

async function runCmd(argv) {
  const { opts, rest } = parseArgs(argv, { opts: ["server", "port", "ready-timeout"] });
  if (!rest.length) usageError("slot run needs: -- COMMAND [ARGS...]");
  if (opts.server && !opts.port) usageError("--server needs --port");
  try { await acquireSlot(); } catch (e) { console.error(`[browser] ${e.message}`); return 75; }
  let server = null, child = null;
  // on SIGINT/SIGTERM: stop the command and the whole server group before the slot is freed
  // (both run in their own process group, so whatever they started goes too); the slot is released after they exit
  onSignalCleanup(async () => { await Promise.all([killGroup(child), killGroup(server)]); });
  try {
    if (opts.server) {
      if (await answers(Number(opts.port))) { console.error(`[browser] port ${opts.port} already answers: refusing to start a second server (stop it, or drop --server)`); return 70; }
      server = spawn("sh", ["-c", opts.server], { detached: true, stdio: ["ignore", "inherit", "inherit"], env: { ...process.env, PORT: String(opts.port) } });
      const until = Date.now() + Number(opts["ready-timeout"] || 180) * 1000;
      while (!(await answers(Number(opts.port)))) {
        if (server.exitCode !== null) { console.error(`[browser] server exited (${server.exitCode}) before answering on ${opts.port}`); return 70; }
        if (Date.now() > until) { console.error(`[browser] server did not answer on ${opts.port} in time`); return 70; }
        await new Promise((r) => setTimeout(r, 1000));
      }
    }
    child = spawn(rest[0], rest.slice(1), { detached: true, stdio: "inherit", env: { ...process.env, BROWSER_SLOT_HELD: "1" } });
    return await new Promise((res) => { child.on("exit", (c, s) => res(c ?? (s ? 128 : 1))); child.on("error", (e) => { console.error(`[browser] ${e.message}`); res(127); }); });
  } finally {
    await Promise.all([killGroup(child), killGroup(server)]);
    releaseSlot();
  }
}

export async function run(argv) {
  const sub = argv[0];
  if (sub === "status") return status();
  if (sub === "run") return runCmd(argv.slice(1));
  usageError("slot status|run (see --help)");
}
