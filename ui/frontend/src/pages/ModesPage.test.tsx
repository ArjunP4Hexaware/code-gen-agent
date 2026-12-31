// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { resetHealthLineCache } from "../components/ErrorCard";
import { ModesPage } from "./ModesPage";

declare global {
  // eslint-disable-next-line no-var
  var IS_REACT_ACT_ENVIRONMENT: boolean | undefined;
}

/* Every API error shows an error card (Chunk C): the "Re-resolve layout"
   checkbox and the chooser's Retry on an unreadable workbook used to swallow
   theirs (.catch(() => {})). Synthetic backend: a fetch stub answering the
   page's calls; the two actions under test fail. */

const HEALTH = "version 0.0.0 · codegen source: src/codegen/__init__.py · overlays: none · "
  + "startup error: none";

const STATUS = {
  state: "done", stages: [], error: null, last_run_label: null, layout_refresh: false,
  selection: { sttm: null, frd: null, vdd: null }, output_parts: ["framework"],
};

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status, headers: { "content-type": "application/json" },
  });
}

const ROUTES: Record<string, () => Response> = {
  "GET /api/demo/status": () => json(200, STATUS),
  "GET /api/demo/live-available": () => json(200, { available: false, reason: "test stub" }),
  "GET /api/demo/output-options": () => json(200, ["notebook", "framework"]),
  "GET /api/demo/workbooks": () => json(200, { workbooks: [
    { name: "STTM_nb_member_risk.xlsx", source: "local", size: 1024, modified: null,
      kind: "unreadable", kind_reason: "the parser timed out" }] }),
  "GET /api/health/facts": () => json(200, { health_line: HEALTH }),
  "POST /api/demo/layout-refresh": () => json(500, {
    detail: "OSError: the state role refused the write",
    error: { type: "OSError", message: "the state role refused the write",
             where: "ui/backend/demo.py:1 in set_layout_refresh" } }),
  "POST /api/demo/workbook/reclassify": () => json(502, {
    detail: "the workspace refused the read of STTM_nb_member_risk.xlsx" }),
};

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  resetHealthLineCache();
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${(init?.method ?? "GET").toUpperCase()} ${String(url).split("?")[0]}`;
    return (ROUTES[key] ?? (() => json(404, { detail: "not found" })))();
  }));
  vi.spyOn(console, "error").mockImplementation(() => {});
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function settle() {
  for (let i = 0; i < 5; i++) await act(async () => { await Promise.resolve(); });
}

async function renderPage(onViewResults?: () => void) {
  await act(async () => {
    root.render(<MemoryRouter>
      <ModesPage onFeedsChanged={() => {}} onViewResults={onViewResults} />
    </MemoryRouter>);
  });
  await settle();
}

function button(text: string): HTMLElement {
  const found = [...host.querySelectorAll<HTMLElement>("button, [role=button]")]
    .find((b) => b.textContent?.trim().startsWith(text));
  if (!found) throw new Error(`no button "${text}" in: ${host.textContent}`);
  return found;
}

describe("the Generate page shows every API error", () => {
  it("a failed 'Re-resolve layout' toggle shows the error card", async () => {
    await renderPage();
    expect(host.textContent).not.toContain("The last action failed.");
    const toggle = [...host.querySelectorAll<HTMLInputElement>("input[type=checkbox]")]
      .find((i) => i.parentElement?.textContent?.includes("Re-resolve layout"))!;
    expect(toggle).toBeTruthy();
    await act(async () => { toggle.click(); });
    await settle();
    expect(host.textContent).toContain("The last action failed.");
    expect(host.textContent).toContain("the state role refused the write");
  });

  it("a failed Retry of an unreadable workbook shows the error card inside the chooser",
     async () => {
    await renderPage();
    await act(async () => { button("Choose documents").click(); });
    await settle();
    // The workbook row's Retry chip (not the volumes section's Retry button).
    const chip = [...host.querySelectorAll<HTMLElement>("span[role=button]")]
      .find((b) => b.textContent?.trim() === "Retry")!;
    expect(chip.title).toContain("read it again");
    await act(async () => { chip.click(); });
    await settle();
    expect(vi.mocked(fetch).mock.calls.some(([url, init]) =>
      String(url) === "/api/demo/workbook/reclassify" && init?.method === "POST")).toBe(true);
    // The chooser covers the page: the card is shown in the modal itself.
    const modal = host.querySelector(".modal")!;
    expect(modal.textContent).toContain("The last action failed.");
    expect(modal.textContent).toContain("the workspace refused the read");
  });
});

/* post80: a run that ended with blocking questions open sends the person to them;
   post256 (Soham, 2026-12-15: "useless when I said proceed with unresolved"): it also
   offers View results - the run generated, its open cells blank and flagged. The
   layout dialog's Continue works with nothing picked. */
describe("blocking questions and the layout dialog", () => {
  function withStatus(extra: Record<string, unknown>) {
    ROUTES["GET /api/demo/status"] = () => json(200, { ...STATUS, ...extra });
  }
  afterEach(() => { ROUTES["GET /api/demo/status"] = () => json(200, STATUS); });

  it("a run with a blocking question offers the jump AND View results (post256)",
     async () => {
    withStatus({
      outcome: "NEEDS_ANSWERS", last_run_label: "demo_x",
      inputs_needed: [{ key: "run.environment.storage_account", question: "the account",
                        feed: "", scope: "run", required: true }],
    });
    await renderPage();
    expect(host.textContent).not.toContain("Complete the blocking questions first.");
    expect(host.textContent).toContain("1 question is still open");
    expect(host.textContent).toContain("blank and flagged");
    expect(host.textContent).toContain("Generated, with open questions");
    expect(host.textContent).toContain("View results");
    const target = host.querySelector<HTMLElement>("#blocking-questions")!;
    target.scrollIntoView = vi.fn();
    await act(async () => { button("Answer the open questions").click(); });
    expect(target.scrollIntoView).toHaveBeenCalled();
  });

  it("View results on the run just adopted navigates without reloading it (post83)",
    async () => {
      withStatus({ outcome: "PASS_WITH_OPEN_INPUTS", last_run_label: "demo_x",
                   label: "demo_x", mode: "live" });
      ROUTES["GET /api/feeds"] = () => json(200, { feeds: [], failures: [], mode: "live",
                                                    label: "demo_x" });
      const hide = vi.fn();
      await renderPage(hide);
      await act(async () => { button("View results →").click(); });
      expect(hide).toHaveBeenCalledTimes(1);          // post101: the sidebar collapses
      const posts = vi.mocked(fetch).mock.calls.map(([url]) => String(url));
      expect(posts.some((u) => u.includes("/api/demo/load-live-run"))).toBe(false);
      delete ROUTES["GET /api/feeds"];
    });

  /* A finished run that held one feed back (2026-12-31, Soham: "makes the user think you
     can't move forwards at all"): the page says the run is finished, names the feed
     left out, and says leaving the question unanswered is fine. */
  it("a held-back feed reads as one feed left out, never a dead end", async () => {
    const item = { key: "feeds[0].x", label: "QUESTION", section: "gaps", answer_as: "text",
                   feed_name: "zq_held", sheet: null, reason: "spaces",
                   question: "Write them with underscores?" };
    withStatus({ outcome: "PASS_WITH_OPEN_INPUTS", last_run_label: "demo_x",
                 needs_answers: [item],
                 blocking: [{ key: item.key, scope: "feed", feed: "zq_held" }] });
    await renderPage();
    expect(host.textContent).toContain("The run is finished — 1 question is still open");
    const effect = host.querySelector('[data-testid="open-questions-effect"]')!;
    expect(effect.textContent).toContain("(zq_held) is missing");
    expect(effect.textContent).toContain("Leaving it unanswered is fine.");
    expect(host.querySelector('[data-testid="unanswered-is-fine"]')?.textContent)
      .toContain("You do not have to answer");
    expect(host.textContent).toContain("held back (no file for it yet)");
    expect(host.textContent).not.toContain("blank and flagged");
    expect(host.textContent).toContain("View results");
  });

  it("a run without one still offers View results", async () => {
    withStatus({ outcome: "PASS_WITH_OPEN_INPUTS", last_run_label: "demo_x" });
    await renderPage();
    expect(host.textContent).toContain("View results");
    expect(host.textContent).not.toContain("Complete the blocking questions first.");
  });

  it("Continue is enabled with nothing picked and proceeds like Proceed with unresolved",
     async () => {
    const sent: unknown[] = [];
    ROUTES["POST /api/demo/layout-answers"] = () => json(200, { ...STATUS, state: "done" });
    withStatus({
      state: "needs_layout",
      layout_questions: [{ document: "sttm", key: "sheets[0]/stage/table", sheet: "sheets[0]",
                           layer: "stage", role: "table", reason: "no header names it",
                           header: ["A", "B"], candidates: [{ col: 1, header: "A" }] }],
    });
    await renderPage();
    // post233: the dialog says a partial answer re-asks the blanks
    expect(host.querySelector('[data-testid="blank-reask-note"]')?.textContent)
      .toContain("Continue asks the blank");
    const cont = button("Continue") as HTMLButtonElement;
    expect(cont.disabled).toBe(false);
    vi.mocked(fetch).mockImplementation(async (url: RequestInfo | URL, init?: RequestInit) => {
      const key = `${(init?.method ?? "GET").toUpperCase()} ${String(url).split("?")[0]}`;
      if (key === "POST /api/demo/layout-answers") sent.push(JSON.parse(String(init?.body)));
      return (ROUTES[key] ?? (() => json(404, { detail: "not found" })))();
    });
    await act(async () => { cont.click(); });
    await settle();
    expect(sent).toHaveLength(1);
    expect((sent[0] as { proceed: boolean }).proceed).toBe(true);
    delete ROUTES["POST /api/demo/layout-answers"];
  });
});

describe("blocking lines the page lists nowhere else", () => {
  afterEach(() => { ROUTES["GET /api/demo/status"] = () => json(200, STATUS); });

  it("the alert names them, and still offers the jump for the listed ones", async () => {
    ROUTES["GET /api/demo/status"] = () => json(200, {
      ...STATUS, outcome: "NEEDS_ANSWERS",
      blocking: [{ key: "feeds[0].src_adls_path", scope: "feed", feed: "zq_a" },
                 { key: "run.environment.storage_account", scope: "run" }],
      inputs_needed: [{ key: "run.environment.storage_account", question: "the account",
                        feed: "", scope: "run", required: true }],
    });
    await renderPage();
    const note = host.querySelector('[aria-label="blocking not answerable here"]')!;
    expect(note.textContent).toContain("feeds[0].src_adls_path");
    expect(note.textContent).not.toContain("storage_account");
    expect(host.textContent).toContain("Answer the open questions");
    // post256: the two keys counted once each (storage_account is in both lists)
    expect(host.textContent).toContain("2 questions are still open");
    expect(host.textContent).toContain("View results");
  });

  it("View results on a blocked run loads it like any finished run (post256)", async () => {
    ROUTES["GET /api/demo/status"] = () => json(200, {
      ...STATUS, outcome: "NEEDS_ANSWERS", last_run_label: "demo_x", label: "demo_x",
      mode: "live",
      inputs_needed: [{ key: "run.environment.storage_account", question: "the account",
                        feed: "", scope: "run", required: true }],
    });
    ROUTES["GET /api/feeds"] = () => json(200, { feeds: [], failures: [], mode: "live",
                                                  label: "demo_x" });
    const hide = vi.fn();
    await renderPage(hide);
    await act(async () => { button("View results →").click(); });
    expect(hide).toHaveBeenCalledTimes(1);
    delete ROUTES["GET /api/feeds"];
  });
});

describe("the pause before generating (post80)", () => {
  afterEach(() => { ROUTES["GET /api/demo/status"] = () => json(200, STATUS); });

  it("asks the run's blocking questions in the dialog, environment first", async () => {
    ROUTES["GET /api/demo/status"] = () => json(200, {
      ...STATUS, state: "needs_layout", pause_kind: "before_generate",
      layout_questions: [
        { document: "run", key: "run.environment.storage_account", sheet: null, layer: null,
          role: "run.environment.storage_account", kind: "text", reason: "required",
          header: [], candidates: [], title: "storage_account of this run's environment" },
        { document: "frd", key: "feeds[0].src_adls_path", sheet: null, layer: null,
          role: "feeds[0].src_adls_path", kind: "text", reason: "no document states it",
          header: [], candidates: [{ value: "/inbound/syn/", source: "convention" }],
          suggested: 0, title: "the landing (inbound) path of zq_a" },
      ],
    });
    await renderPage();
    expect(host.textContent).toContain("Paused before generating");
    expect(host.textContent).not.toContain("the layout needs a human decision");
    const text = host.textContent ?? "";
    // P3: one card per feed - the run's card first, then the feed's
    expect(text.indexOf("This run (environment)")).toBeLessThan(text.indexOf("Feed 1"));
    expect([...host.querySelectorAll("section.question-card")].map((c) => c.getAttribute("data-card")))
      .toEqual(["run", "feed:0"]);
    expect(host.textContent).not.toContain("Re-resolve layout");
    expect(host.textContent).not.toContain("Ask the model for advice");
    expect((button("Continue") as HTMLButtonElement).disabled).toBe(false);
  });
});

/* Cancel run beside the blocking questions a stopped run left: one click posts
   /api/demo/cancel and the page shows the idle status it answers with. */
describe("Cancel run beside a stopped run's questions", () => {
  const QUESTION = { key: "feeds[0].delimiter", label: "QUESTION", section: "frd",
                     answer_as: "text", feed_name: "f", sheet: null, reason: "blank",
                     question: "Which delimiter?" };
  const HELD = { ...STATUS, state: "needs_answers", outcome: "NEEDS_ANSWERS",
                 needs_answers: [QUESTION], blocking: [{ key: QUESTION.key, scope: "feed", feed: "f" }] };

  it("drops the questions and the page goes back to idle", async () => {
    let current: unknown = HELD;
    const posts: string[] = [];
    ROUTES["GET /api/demo/status"] = () => json(200, current);
    ROUTES["POST /api/demo/cancel"] = () => {
      posts.push("/api/demo/cancel");
      current = { ...STATUS, state: "idle" };
      return json(200, current);
    };
    try {
      await renderPage();
      expect(host.textContent).toContain("Answer the blocking questions");
      await act(async () => { button("Cancel run").click(); });
      await settle();
      expect(posts).toEqual(["/api/demo/cancel"]);
      expect(host.textContent).not.toContain("Answer the blocking questions");
      expect([...host.querySelectorAll("button")].some(
        (b) => b.textContent?.trim() === "Cancel run")).toBe(false);
    } finally {
      ROUTES["GET /api/demo/status"] = () => json(200, STATUS);
      delete ROUTES["POST /api/demo/cancel"];
    }
  });

  it("is not offered on a finished run with nothing to answer", async () => {
    await renderPage();
    expect([...host.querySelectorAll("button")].some(
      (b) => b.textContent?.trim() === "Cancel run")).toBe(false);
  });
});
