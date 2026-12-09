// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ClusteringField, clusteringLines } from "./ClusteringField";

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
});

function type(el: HTMLTextAreaElement, value: string) {
  const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")!.set!;
  setter.call(el, value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
}

const button = (text: string) =>
  Array.from(host.querySelectorAll("button")).find((b) => b.textContent === text);

describe("ClusteringField (post241)", () => {
  it("splits the text into trimmed, non-empty lines", () => {
    expect(clusteringLines(" A, B \n\n T1: C \n")).toEqual(["A, B", "T1: C"]);
  });

  it("applies the typed rules and shows the backend's reason when one is refused", async () => {
    const onApply = vi.fn().mockResolvedValue("clustering line 1: 5 columns - Databricks clusters a table on at most 4");
    act(() => root.render(
      <ClusteringField selected={null} maxColumns={4} disabled={false} onApply={onApply} />));
    expect(host.textContent).toContain("at most 4 columns per rule");
    expect(button("Use these columns")!.disabled).toBe(true);   // nothing typed yet
    expect(button("Back to AUTO")).toBeUndefined();              // nothing chosen yet
    const box = host.querySelector("textarea")!;
    await act(async () => type(box, "SYN_T: A, B, C, D, E\n"));
    await act(async () => button("Use these columns")!.click());
    expect(onApply).toHaveBeenCalledWith(["SYN_T: A, B, C, D, E"]);
    expect(host.querySelector('[role="alert"]')!.textContent).toContain("at most 4");
  });

  it("shows a kept choice and goes back to AUTO with null", async () => {
    const onApply = vi.fn().mockResolvedValue(null);
    act(() => root.render(
      <ClusteringField selected={["A, B"]} maxColumns={4} disabled={false} onApply={onApply} />));
    expect(host.querySelector("textarea")!.value).toBe("A, B");
    expect(host.querySelector('[role="status"]')!.textContent).toContain("next run");
    await act(async () => button("Back to AUTO")!.click());
    expect(onApply).toHaveBeenCalledWith(null);
  });

  it("is read-only while a run is going", () => {
    act(() => root.render(
      <ClusteringField selected={["A"]} maxColumns={4} disabled={true} onApply={vi.fn()} />));
    expect(host.querySelector("textarea")!.disabled).toBe(true);
    expect(button("Back to AUTO")!.disabled).toBe(true);
  });
});
