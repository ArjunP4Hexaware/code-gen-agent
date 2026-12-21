// Headless check of the App's STTM-only run (post267) on a LOCAL mock App
// (tools/check/serve_local.sh): upload a synthetic EDH STTM through the drop zone, switch
// STTM only on, Generate -> Confirm, wait, then check the result card (tables, the DDL + log
// downloads, no View results), answer the open questions in the page and re-run, and check
// 390 px for sideways scroll. Synthetic workbook only (never a client file):
//
//   node tools/check/ui_sttm_only.cjs <synthetic .xlsx> [app url] [out dir]
//
// Exit 0 = every check passed, 1 = findings, 2 = the walk broke. Needs dev_bootstrap's
// Chromium (PLAYWRIGHT_BROWSERS_PATH=/tmp/pw, LD_LIBRARY_PATH as in RESTART.md).
const path = require("path");
const fs = require("fs");
const { chromium } = require(path.join(__dirname, "..", "..", "ui", "frontend",
                                       "node_modules", "playwright"));

const workbook = process.argv[2];
const base = (process.argv[3] || "http://127.0.0.1:8599").replace(/\/$/, "");
const outDir = process.argv[4] || "/tmp/ui_sttm_only";
fs.mkdirSync(outDir, { recursive: true });
const findings = [];
const check = (ok, what) => { console.log(`${ok ? "ok  " : "FAIL"} ${what}`); if (!ok) findings.push(what); };

(async () => {
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1366, height: 900 } })).newPage();
  const errors = [];
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", (e) => errors.push(`pageerror: ${e.message}`));
  const status = () => page.evaluate(async () => (await fetch("/api/demo/status")).json());
  const settle = async (from) => {
    for (let i = 0; i < 120; i++) {
      await page.waitForTimeout(1000);
      const s = await status();
      if (s.state !== "running" && s.state !== from) return s;
      if (s.state !== "running" && i > 3) return s;
    }
    return status();
  };

  await page.goto(base + "/", { waitUntil: "networkidle", timeout: 60000 });
  // a clean start on the local App: no STTM chosen, the switch off, no run left
  await page.evaluate(async () => {
    await fetch("/api/demo/cancel", { method: "POST" });
    await fetch("/api/demo/workbook", { method: "DELETE" });
    await fetch("/api/demo/sttm-only", { method: "POST", headers: { "content-type": "application/json" },
                                         body: JSON.stringify({ enabled: false }) });
  });
  await page.reload({ waitUntil: "networkidle" });
  await page.locator('.dropzone input[type="file"]').setInputFiles(workbook);
  for (let i = 0; i < 60; i++) {
    const s = await status();
    if (s.selection?.sttm && s.selection_job?.state !== "running") break;
    await page.waitForTimeout(1000);
  }
  await page.waitForTimeout(1500);
  check((await status()).selection?.sttm === path.basename(workbook), "the uploaded STTM is chosen");

  await page.getByLabel(/STTM only/).click();
  await page.waitForTimeout(800);
  check((await status()).sttm_only === true, "the switch reached the backend");
  check(await page.getByText("FRD · not used (STTM only)").isVisible(), "the FRD row says not used");
  check(await page.getByText("1 of 1 required chosen").isVisible(), "1 of 1 required chosen");
  const generate = page.getByRole("button", { name: "Generate Documents" });
  check(await generate.isEnabled(), "Generate is enabled with no FRD");
  await generate.click();
  check(await page.getByText(/STTM only: the DDL is read from the STTM alone/).isVisible(), "the confirm dialog: no model");
  await page.screenshot({ path: path.join(outDir, "1-confirm.png"), fullPage: true });
  await page.getByRole("button", { name: /^Confirm/ }).click();

  let s = await settle("idle");
  check(s.state === "done" && s.sttm_only_result?.tables?.written === 1,
        `first run: state ${s.state}, tables ${JSON.stringify(s.sttm_only_result?.tables)}`);
  await page.waitForTimeout(1500);
  await page.screenshot({ path: path.join(outDir, "2-first-run.png"), fullPage: true });
  check(await page.getByText(/1 of 3 target tables written/).isVisible(), "the card counts the tables");
  const links = await page.locator('a[href^="/api/demo/sttm-only/files/"]').count();
  check(links === 2, `two downloads (got ${links})`);
  check((await page.getByRole("button", { name: /View results/ }).count()) === 0, "no View results");
  const href = await page.locator('a[href^="/api/demo/sttm-only/files/"]').first().getAttribute("href");
  const got = await page.evaluate(async (u) => { const r = await fetch(u); return [r.status, (await r.text()).slice(0, 40)]; }, href);
  check(got[0] === 200 && got[1].startsWith("-- GENERATED"), `the DDL download (${got[0]})`);

  // answer the open questions in the page: a candidate where offered, else a typed value
  const typed = { "target_catalog": "syn_edh", "target_schema": "syn_gold",
                  "fact_gamma.gamma_value.target_type": "INT",
                  "fact_gamma.gamma late.column_name": "gamma_late",
                  "fact_gamma.3_month_total.nullable": "NULLABLE" };
  const asked = (s.needs_answers || []).map((i) => i.key);
  check(Object.keys(typed).every((k) => asked.includes(k)), `the questions are listed (${asked.length})`);
  const boxes = page.locator('#blocking-questions input[type="text"]');
  const n = await boxes.count();
  for (let i = 0; i < n; i++) {
    const box = boxes.nth(i);
    const key = Object.keys(typed).find((k) => (s.needs_answers || [])[i]?.key === k);
    if (key) await box.fill(typed[key]);
  }
  await page.screenshot({ path: path.join(outDir, "3-answered.png"), fullPage: true });
  const rerun = page.getByRole("button", { name: /^Re-run with/ });
  if (await rerun.count()) {
    await rerun.click();
    await page.getByRole("button", { name: /^Confirm/ }).click();
    s = await settle("done");
    await page.waitForTimeout(1500);
    check(s.state === "done" && s.sttm_only_result?.tables?.written === 3,
          `re-run: state ${s.state}, tables ${JSON.stringify(s.sttm_only_result?.tables)}`);
    await page.screenshot({ path: path.join(outDir, "4-rerun.png"), fullPage: true });
  } else {
    check(false, "a Re-run button");
  }

  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(800);
  const wide = await page.evaluate(() => document.documentElement.scrollWidth);
  check(wide <= 390, `no sideways scroll at 390 px (scrollWidth ${wide})`);
  await page.screenshot({ path: path.join(outDir, "5-390px.png"), fullPage: true });
  check(errors.length === 0, `no console errors (${errors.length}${errors.length ? ": " + errors[0].slice(0, 120) : ""})`);
  await browser.close();
  process.exit(findings.length ? 1 : 0);
})().catch((e) => { console.error(`walk broke: ${e.message}`); process.exit(2); });
