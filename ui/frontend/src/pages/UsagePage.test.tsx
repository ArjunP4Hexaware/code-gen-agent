// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { UsageReport } from "../api";
import { UsagePage } from "./UsagePage";

declare global {
  // eslint-disable-next-line no-var
  var IS_REACT_ACT_ENVIRONMENT: boolean | undefined;
}

/* post252: the Usage page against a fetch stub - a usage admin sees everyone's runs
   (People, By person, Feedback), anyone else only their own. Synthetic users only. */

const report = (over: Partial<UsageReport> = {}): UsageReport => ({
  scope: "own", user: "alice@example.com", usage_admin: false,
  range: { from: null, to: null }, counting_since: "2026-12-01",
  totals: { runs: 2, users: 1, completed: 1, needs_answers: 1, failed: 0, live_runs: 1,
            cost_usd: 0.5, runs_with_cost: 1, median_cost_usd: 0.5, median_minutes: 2.5 },
  statuses: { PASS: 1, NEEDS_ANSWERS: 1 }, kinds: { new: 2 },
  weeks: [{ week: "2026-11-30", runs: 2, users: 1, completed: 1, failed: 0, cost_usd: 0.5 }],
  users: [{ user: "alice@example.com", runs: 2, completed: 1, needs_answers: 1, failed: 0,
            cost_usd: 0.5, last_active: "2026-12-02T10:00:00+00:00" }],
  feedback: null, generated_at: "2026-12-11T10:00:00+00:00",
  ...over,
});

let host: HTMLDivElement;
let root: Root;
let body: UsageReport;
let urls: string[];

function reply(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });
}

beforeEach(() => {
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  body = report();
  urls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    urls.push(url);
    return url.startsWith("/api/usage") ? reply(body) : reply({ detail: "unexpected" }, 404);
  }));
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});

afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.unstubAllGlobals();
});

async function render() {
  await act(async () => root.render(<UsagePage />));
  await act(async () => { await Promise.resolve(); });
}

describe("Usage page (post252)", () => {
  it("shows a loading card before the first answer", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    await act(async () => root.render(<UsagePage />));
    expect(host.querySelector(".loading-card")).not.toBeNull();
    expect(host.textContent).not.toContain("No runs");
  });

  it("shows your own runs without the People figures", async () => {
    await render();
    expect(host.querySelectorAll("h1")).toHaveLength(1);
    expect(host.textContent).toContain("Your runs");
    expect(host.textContent).toContain("counted since");
    expect(host.textContent).toContain("$0.50");
    expect(host.textContent).not.toContain("By person");
    expect(host.textContent).not.toContain("People");
  });

  it("shows everyone's runs to a usage admin", async () => {
    body = report({ scope: "all", usage_admin: true, feedback: { total: 3, open: 1 } });
    await render();
    expect(host.textContent).toContain("Everyone's runs");
    expect(host.textContent).toContain("By person");
    expect(host.textContent).toContain("alice@example.com");
    expect(host.textContent).toContain("1 open");
  });

  it("says when nothing is counted yet", async () => {
    body = report({ counting_since: null, totals: { ...report().totals, runs: 0 }, weeks: [], users: [] });
    await render();
    expect(host.textContent).toContain("No runs counted yet");
  });

  it("asks for the chosen date range", async () => {
    await render();
    const [fromInput] = host.querySelectorAll<HTMLInputElement>("input[type=date]");
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(fromInput, "2026-12-02");
      fromInput.dispatchEvent(new Event("input", { bubbles: true }));
    });
    await act(async () => {
      host.querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    expect(urls.at(-1)).toBe("/api/usage?from=2026-12-02");
  });
});
