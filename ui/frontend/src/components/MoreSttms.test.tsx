// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api";
import { MoreSttms } from "./MoreSttms";

declare global {
  // eslint-disable-next-line no-var
  var IS_REACT_ACT_ENVIRONMENT: boolean | undefined;
}

let host: HTMLDivElement;
let root: Root;

beforeEach(() => {
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  host = document.createElement("div");
  document.body.appendChild(host);
  root = createRoot(host);
});

afterEach(() => {
  act(() => root.unmount());
  host.remove();
  vi.restoreAllMocks();
});

const button = (text: string) =>
  Array.from(host.querySelectorAll("button")).find((b) => b.textContent?.trim() === text);
const flush = () => act(async () => { await Promise.resolve(); await Promise.resolve(); });

describe("MoreSttms (post245)", () => {
  it("shows nothing before the first STTM is chosen", () => {
    act(() => root.render(<MoreSttms sttm={null} more={[]} disabled={false} onChanged={() => {}} />));
    expect(host.textContent).toBe("");
  });

  it("offers only STTM workbooks not already in the run, and adds the picked one", async () => {
    vi.spyOn(api, "demoWorkbooks").mockResolvedValue({ workbooks: [
      { name: "STTM_a.xlsx", source: "x", selected: true, kind: "sttm" },
      { name: "STTM_b.xlsx", source: "x", selected: false, kind: "sttm" },
      { name: "STTM_c.xlsx", source: "x", selected: false, kind: "sttm" },
      { name: "VDD_d.xlsx", source: "x", selected: false, kind: "vdd" },
    ] } as never);
    const add = vi.spyOn(api, "addMoreSttm").mockResolvedValue({ added: "STTM_c.xlsx", more: [] });
    const changed = vi.fn();
    act(() => root.render(<MoreSttms sttm="STTM_a.xlsx" more={["STTM_b.xlsx"]} disabled={false}
                                     onChanged={changed} />));
    expect(host.textContent).toContain("STTM_b.xlsx");
    act(() => button("Add an STTM…")!.click());
    await flush();
    const select = host.querySelector("select")!;
    const offered = Array.from(select.options).map((o) => o.value).filter(Boolean);
    expect(offered).toEqual(["STTM_c.xlsx"]);
    await act(async () => {
      select.value = "STTM_c.xlsx";
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    await flush();
    expect(add).toHaveBeenCalledWith("STTM_c.xlsx");
    expect(changed).toHaveBeenCalled();
  });

  it("removes a further STTM and is disabled while a run is in progress", async () => {
    const remove = vi.spyOn(api, "removeMoreSttm").mockResolvedValue({ removed: "STTM_b.xlsx", more: [] });
    act(() => root.render(<MoreSttms sttm="STTM_a.xlsx" more={["STTM_b.xlsx"]} disabled={true}
                                     onChanged={() => {}} />));
    expect(button("Remove")!.disabled).toBe(true);
    expect(button("Add an STTM…")!.disabled).toBe(true);
    act(() => root.render(<MoreSttms sttm="STTM_a.xlsx" more={["STTM_b.xlsx"]} disabled={false}
                                     onChanged={() => {}} />));
    await act(async () => { button("Remove")!.click(); });
    await flush();
    expect(remove).toHaveBeenCalledWith("STTM_b.xlsx");
  });
});
