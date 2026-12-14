import { describe, expect, it } from "vitest";
import css from "./styles.css?raw";

/* post253: no sideways scroll at 390 px (ui/AGENTS.md). Seen by tools/check/ui_overflow.cjs on
   the mock App: a hint list's long <code> key (Generate, after a run with open answers) and the
   feed-card grid's 340px column floor (Results, folds open). The browser check is the proof;
   this pins the two rules so a CSS edit cannot drop them unnoticed. */
describe("narrow screens", () => {
  it("wraps the long keys in a hint list", () => {
    expect(css).toMatch(/ul\.hint code\s*\{[^}]*overflow-wrap:\s*anywhere/);
  });

  it("never lets a feed-card column be wider than its grid", () => {
    const start = css.indexOf(".card-grid {");
    const body = css.slice(start, css.indexOf("}", start));
    expect(body).toMatch(/minmax\(min\(340px, 100%\), 1fr\)/);
  });
});
