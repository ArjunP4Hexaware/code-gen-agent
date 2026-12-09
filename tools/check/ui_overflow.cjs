// The "no sideways scroll at 390 px" check (ui/AGENTS.md, post157) against a local mock
// App (tools/check/serve_local.sh). Each page is checked twice: as it opens, and with every
// <details> fold opened (a folded table / path overflows only once opened). Prints the
// page width and up to 8 offending elements (tag.class + size only, never their text).
//
//   node tools/check/ui_overflow.cjs [base url] [paths, comma-separated] [width]
//
// Needs dev_bootstrap's Chromium (PLAYWRIGHT_BROWSERS_PATH=/tmp/pw, LD_LIBRARY_PATH as in
// RESTART.md). Exit 0 = no page scrolls sideways, 1 = one does, 2 = the check broke.
const path = require("path");
const { chromium } = require(path.join(__dirname, "..", "..", "ui", "frontend",
                                       "node_modules", "playwright"));

const base = (process.argv[2] || "http://127.0.0.1:8599").replace(/\/$/, "");
const paths = (process.argv[3] || "/,/results,/feedback").split(",");
const width = Number(process.argv[4] || 390);

(async () => {
  const browser = await chromium.launch();
  let bad = 0;
  for (const p of paths) {
    for (const opened of [false, true]) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      await page.goto(base + p);
      await page.waitForSelector("h1");
      await page.waitForLoadState("networkidle");
      if (opened) {
        await page.evaluate(() => document.querySelectorAll("details")
          .forEach((d) => { d.open = true; }));
        await page.waitForTimeout(300);
      }
      const r = await page.evaluate(() => {
        const vw = window.innerWidth;
        const out = [];
        for (const el of document.querySelectorAll("body *")) {
          const b = el.getBoundingClientRect();
          const spills = el.scrollWidth > el.clientWidth + 1
            && getComputedStyle(el).overflowX === "visible";
          const past = b.right > vw + 1;
          const kids = [...el.children].some((c) => c.getBoundingClientRect().right > vw + 1
            || c.scrollWidth > c.clientWidth + 1);
          if ((past || spills) && b.width > 0 && !kids) {
            out.push(`${el.tagName}.${el.className} right=${Math.round(b.right)}`
              + ` w=${Math.round(b.width)} scrollW=${el.scrollWidth}`);
          }
        }
        return { scrollW: document.documentElement.scrollWidth, vw, leaves: out.slice(0, 8) };
      });
      const over = r.scrollW > r.vw;
      if (over) bad += 1;
      console.log(`${over ? "OVERFLOW" : "ok      "} ${p} ${opened ? "(folds open)" : "(as opened)"}`
        + ` page width ${r.scrollW} / ${r.vw}`);
      if (over) r.leaves.forEach((l) => console.log("    " + l));
      await page.close();
    }
  }
  await browser.close();
  process.exit(bad ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
