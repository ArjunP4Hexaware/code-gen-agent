// Headless end-to-end run on a deployed App: Generate page -> "Generate Documents" ->
// the confirm dialog's button -> wait until the run settles -> Results. Runs the App's
// CURRENT selection (whatever pair is chosen there). On an App with a live provider this
// is a LIVE run (documents go to the model; Layer 2 stays a separate button): allowed on
// the deployed App without a per-run ask - report pair / outcome / counts only.
//
//   CODEGEN_BEARER=<OAuth token> node tools/check/ui_run.cjs <app url> [out dir]
//
// Prints the run's state, outcome, stage names and counts - never document text (pipe it
// through tools/check/mask.py anyway). Exit 0 = the run settled with no console error,
// 1 = findings, 2 = the walk broke.
const path = require("path");
const fs = require("fs");
const { chromium } = require(path.join(__dirname, "..", "..", "ui", "frontend",
                                       "node_modules", "playwright"));

const base = (process.argv[2] || "http://127.0.0.1:8599").replace(/\/$/, "");
const outDir = process.argv[3] || "/tmp/ui_run";
fs.mkdirSync(outDir, { recursive: true });
const SETTLED = new Set(["idle", "done", "failed", "cancelled", "needs_answers", "needs_layout"]);

(async () => {
  const browser = await chromium.launch();
  const ctxOpts = { viewport: { width: 1366, height: 900 } };
  if (process.env.CODEGEN_BEARER) {
    ctxOpts.extraHTTPHeaders = { Authorization: `Bearer ${process.env.CODEGEN_BEARER}` };
  }
  const page = await (await browser.newContext(ctxOpts)).newPage();
  const errors = [];
  const http = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  page.on("response", (r) => {
    if (r.status() >= 400 && r.url().startsWith(base)) {
      http.push(`${r.status()} ${new URL(r.url()).pathname.split("/").slice(0, 4).join("/")}`);
    }
  });
  const status = () => page.evaluate(async () => (await fetch("/api/demo/status")).json());

  await page.goto(base + "/", { waitUntil: "networkidle", timeout: 60000 });
  const before = await status();
  console.log(`before: state ${before.state}, mode ${before.mode}`);
  await page.getByRole("button", { name: "Generate Documents" }).click({ timeout: 30000 });
  const confirm = page.getByRole("button", { name: /^Confirm/ });
  await confirm.waitFor({ timeout: 15000 });
  console.log(`confirm: ${(await confirm.textContent()).trim()}`);
  await page.screenshot({ path: path.join(outDir, "1-confirm.png"), fullPage: true });
  const t0 = Date.now();
  await confirm.click();

  let s = null;
  let started = false;
  for (let i = 0; i < 240; i++) {           // up to 20 min, 5 s apart
    await page.waitForTimeout(5000);
    s = await status();
    if (!SETTLED.has(s.state)) started = true;
    if (started && SETTLED.has(s.state)) break;
    if (!started && i >= 6 && SETTLED.has(s.state)) break;   // settled before we looked
  }
  const secs = Math.round((Date.now() - t0) / 1000);
  await page.screenshot({ path: path.join(outDir, "2-generate-after.png"), fullPage: true });
  const n = (x) => (Array.isArray(x) ? x.length : 0);
  console.log(`after:  state ${s.state} in ${secs} seconds, error ${s.error ? "yes" : "none"}`);
  console.log(`outcome: ${typeof s.outcome === "string" ? s.outcome
    : JSON.stringify(s.outcome && (s.outcome.verdict || s.outcome.kind || Object.keys(s.outcome)))}`);
  console.log(`stages (${n(s.stages)}): ${(s.stages || []).map((x) => x.stage).join(", ")}`);
  console.log(`counts: needs_answers ${n(s.needs_answers)}, blocking ${n(s.blocking)}, ` +
              `inputs_needed ${n(s.inputs_needed)}, set_aside ${n(s.set_aside)}, ` +
              `model calls ${(s.model_usage || []).reduce((a, u) => a + (u.calls || 0), 0)}`);

  await page.goto(base + "/results", { waitUntil: "networkidle", timeout: 60000 });
  await page.waitForSelector("h1", { timeout: 30000 });
  await page.screenshot({ path: path.join(outDir, "3-results.png"), fullPage: true });
  const feeds = await page.evaluate(async () => (await fetch("/api/feeds")).json());
  const verdicts = {};
  (feeds.feeds || []).forEach((f) => {
    const v = f.verdict || f.outcome || "?";
    verdicts[v] = (verdicts[v] || 0) + 1;
  });
  console.log(`results: ${n(feeds.feeds)} feed(s) ${JSON.stringify(verdicts)}, ` +
              `failures ${n(feeds.failures)}, crashed panels ` +
              `${await page.locator(".error-boundary").count()}`);
  console.log(`console errors: ${errors.length}, api >= 400: ${http.length}`);
  errors.forEach((e) => console.log(`  - ${e.slice(0, 300)}`));
  http.forEach((h) => console.log(`  - ${h}`));
  await browser.close();
  process.exit(errors.length || http.length || !SETTLED.has(s.state) ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
