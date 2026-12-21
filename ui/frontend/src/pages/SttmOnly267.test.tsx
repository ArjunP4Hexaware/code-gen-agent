// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ModesPage } from "./ModesPage";

declare global {
  // eslint-disable-next-line no-var
  var IS_REACT_ACT_ENVIRONMENT: boolean | undefined;
}

/* post267: the STTM-only switch (an EDH / BSL STTM, no FRD) and its result card.
   Synthetic backend: a fetch stub that records the switch posts. */

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status, headers: { "content-type": "application/json" },
  });
}

let status: Record<string, unknown>;
let uploads: string[];
let switched: boolean[];
let environment: Record<string, unknown> | null;

const routes = (): Record<string, (init?: RequestInit) => Response> => ({
  "GET /api/demo/status": () => json(200, status),
  "GET /api/demo/live-available": () => json(200, { available: true, transport: {
    kind: "mock", label: "mock provider", detected_by: "test stub", runtime: null } }),
  "GET /api/demo/output-options": () => json(200, ["framework"]),
  "GET /api/demo/workbooks": () => json(200, { workbooks: [] }),
  "GET /api/demo/environment": () =>
    environment ? json(200, environment) : json(404, { detail: "not found" }),
  "POST /api/demo/sttm-only": (init) => {
    const enabled = JSON.parse(String(init?.body)).enabled as boolean;
    switched.push(enabled);
    status = { ...status, sttm_only: enabled };
    return json(200, status);
  },
  "POST /api/demo/upload": (init) => {
    const form = init?.body as FormData;
    uploads.push(`${form.get("kind")}:${(form.get("file") as File).name}`);
    return json(200, { stored: "x", kind: String(form.get("kind")), selected: true });
  },
});

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  uploads = [];
  switched = [];
  environment = null;
  status = { state: "idle", stages: [], error: null, last_run_label: null,
             layout_refresh: false, selection: { sttm: null, frd: null, vdd: null },
             output_parts: ["framework"] };
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${(init?.method ?? "GET").toUpperCase()} ${String(url).split("?")[0]}`;
    const route = routes()[key];
    return route ? route(init) : json(404, { detail: "not found" });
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
  for (let i = 0; i < 6; i++) await act(async () => { await Promise.resolve(); });
}

async function renderPage() {
  await act(async () => {
    root.render(<MemoryRouter><ModesPage onFeedsChanged={() => {}} /></MemoryRouter>);
  });
  await settle();
}

const chosenSttm = { selection: { sttm: "STTM_syn.xlsx", frd: null, vdd: null } };

describe("STTM only", () => {
  it("without it, an STTM with no FRD cannot generate", async () => {
    status = { ...status, ...chosenSttm };
    await renderPage();
    expect(host.textContent).toContain("1 of 2 required chosen");
    expect(host.textContent).toContain("No FRD is paired with this STTM");
  });

  it("the switch posts, and then the STTM alone is enough", async () => {
    status = { ...status, ...chosenSttm };
    await renderPage();
    const box = [...host.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')]
      .find((b) => b.closest("label")?.textContent?.includes("STTM only"))!;
    await act(async () => { box.click(); });
    await settle();
    expect(switched).toEqual([true]);
    expect(host.textContent).toContain("1 of 1 required chosen");
    expect(host.textContent).toContain("FRD · not used (STTM only)");
    expect(host.textContent).not.toContain("No FRD is paired with this STTM");
    const generate = [...host.querySelectorAll<HTMLButtonElement>("button")]
      .find((b) => b.textContent?.includes("Generate Documents"))!;
    expect(generate.disabled).toBe(false);
  });

  it("a finished run shows its tables and downloads, never View results", async () => {
    status = { ...status, ...chosenSttm, sttm_only: true, state: "done", outcome: "PASS",
               needs_answers: [],
               sttm_only_result: { label: "demo_x", outcome: "PASS",
                                   tables: { read: 3, written: 3, held: 0 },
                                   files: [{ name: "syn_EDH_DDL.txt", kind: "edh_ddl" },
                                           { name: "syn_EDH_LOAD_DRAFT.sql", kind: "edh_ddl" },
                                           { name: "syn_EDH_LOG.md", kind: "edh_ddl" }] } };
    await renderPage();
    expect(host.textContent).toContain("3 of 3 target tables written");
    const links = [...host.querySelectorAll<HTMLAnchorElement>(
      'a[href^="/api/demo/sttm-only/files/"]')].map((a) => a.getAttribute("href"));
    expect(links).toEqual(["/api/demo/sttm-only/files/syn_EDH_DDL.txt",
                           "/api/demo/sttm-only/files/syn_EDH_LOAD_DRAFT.sql",
                           "/api/demo/sttm-only/files/syn_EDH_LOG.md"]);
    // post268: the load draft is labelled as a draft, never as runnable SQL
    expect(host.textContent).toContain("Load draft - for review, not runnable until every OPEN is filled");
    expect(host.textContent).not.toContain("View results");
  });

  it("the confirm dialog says no model is called", async () => {
    status = { ...status, ...chosenSttm, sttm_only: true };
    await renderPage();
    const generate = [...host.querySelectorAll<HTMLButtonElement>("button")]
      .find((b) => b.textContent?.includes("Generate Documents"))!;
    await act(async () => { generate.click(); });
    await settle();
    expect(host.textContent).toContain("Write the target DDL from this STTM?");
    expect(host.textContent).toContain("no model is called");
  });
});
