// Read-only headless walk of a deployed App: every page, every feed, every feed tab, in
// light and dark theme. Per page it records console errors, page errors, API responses
// >= 400, crashed panels (.error-boundary) and error cards. It clicks nothing that writes
// (no run, no upload, no decision), so it never bills a model call.
//
//   CODEGEN_BEARER=<OAuth token> node tools/check/ui_walk.cjs <app url> [out dir]
//
// Output names feeds by index (#0, #1 ...) and API paths with the slug replaced by
// <slug> - feed slugs carry client text (AGENTS.md "Client documents"). Needs
// dev_bootstrap's Chromium (PLAYWRIGHT_BROWSERS_PATH=/tmp/pw, LD_LIBRARY_PATH as in
// RESTART.md). Exit 0 = clean, 1 = findings, 2 = the walk itself broke.
const path = require("path");
const fs = require("fs");
const { chromium } = require(path.join(__dirname, "..", "..", "ui", "frontend",
                                       "node_modules", "playwright"));

const base = (process.argv[2] || "http://127.0.0.1:8599").replace(/\/$/, "");
const outDir = process.argv[3] || "/tmp/ui_walk";
fs.mkdirSync(outDir, { recursive: true });
const TABS = ["overview", "rules", "candidates", "notebook", "code", "report"];

(async () => {
  const browser = await chromium.launch();
  const ctxOpts = { viewport: { width: 1366, height: 900 } };
  if (process.env.CODEGEN_BEARER) {
    ctxOpts.extraHTTPHeaders = { Authorization: `Bearer ${process.env.CODEGEN_BEARER}` };
  }
  let slugs = [];
  const scrub = (s) => slugs.reduce((acc, x) => acc.split(x).join("<slug>"),
                                    s.replace(base, ""));
  const findings = [];
  let pages = 0;

  for (const theme of ["light", "dark"]) {
    const ctx = await browser.newContext({ ...ctxOpts, colorScheme: theme });
    const page = await ctx.newPage();
    let cur = { console: [], http: [] };
    page.on("console", (m) => { if (m.type() === "error") cur.console.push(m.text()); });
    page.on("pageerror", (e) => cur.console.push(`pageerror: ${e.message}`));
    page.on("response", (r) => {
      if (r.status() >= 400 && r.url().startsWith(base)) cur.http.push(`${r.status()} ${r.url()}`);
    });

    if (!slugs.length) {
      await page.goto(base + "/", { waitUntil: "networkidle", timeout: 60000 });
      const feeds = await page.evaluate(async () => (await fetch("/api/feeds")).json());
      const list = Array.isArray(feeds) ? feeds : (feeds.feeds || []);
      slugs = list.map((f) => f.feed_slug || f.slug).filter(Boolean);
    }
    const targets = [["generate", "/"], ["results", "/results"], ["feedback", "/feedback"]];
    slugs.forEach((s, i) => TABS.forEach((t) =>
      targets.push([`feed#${i}:${t}`, `/feeds/${encodeURIComponent(s)}?tab=${t}`])));

    for (const [label, url] of targets) {
      cur = { console: [], http: [] };
      let status = null;
      try {
        const resp = await page.goto(base + url, { waitUntil: "networkidle", timeout: 60000 });
        status = resp && resp.status();
        await page.waitForSelector("h1", { timeout: 30000 });
      } catch (e) {
        cur.console.push(`walk: ${e.message.split("\n")[0]}`);
      }
      const crashed = await page.locator(".error-boundary").count();
      const cards = await page.locator(".error-card").count();
      pages += 1;
      const bad = (status && status >= 400) || crashed || cur.console.length || cur.http.length;
      if (bad) {
        const png = path.join(outDir, `${theme}-${label.replace(/[^a-z0-9#]+/gi, "_")}.png`);
        await page.screenshot({ path: png, fullPage: true });
        findings.push({ theme, label, status, crashed, cards,
                        console: cur.console.map(scrub), http: cur.http.map(scrub), png });
      } else if (cards) {
        // an error card can be the App's correct answer (a FAIL feed); list, not a finding
        console.log(`note  ${theme} ${label}: ${cards} error card(s) shown`);
      }
    }
    await ctx.close();
  }
  await browser.close();

  console.log(`feeds: ${slugs.length}  pages visited: ${pages}  findings: ${findings.length}`);
  for (const f of findings) {
    console.log(`FIND  ${f.theme} ${f.label}: status ${f.status}, crashed panels ${f.crashed}`);
    f.http.forEach((h) => console.log(`   http  ${h}`));
    f.console.forEach((c) => console.log(`   error ${c.slice(0, 300)}`));
    console.log(`   shot  ${f.png}`);
  }
  process.exit(findings.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
