// @vitest-environment jsdom
import { act } from "react-dom/test-utils";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it } from "vitest";
import { MANUAL_FILE, MANUAL_HREF, ManualLink } from "./ManualLink";
import pdf from "../../public/codegen-agent-user-manual.pdf?raw";

/* post269: the header's "User manual" link downloads the PDF that ships in public/. */

declare global {
  // eslint-disable-next-line no-var
  var IS_REACT_ACT_ENVIRONMENT: boolean | undefined;
}

let host: HTMLDivElement;
let root: Root;

afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
});

describe("ManualLink", () => {
  it("downloads the PDF under a readable name", () => {
    globalThis.IS_REACT_ACT_ENVIRONMENT = true;
    host = document.createElement("div");
    document.body.appendChild(host);
    root = createRoot(host);
    act(() => root.render(<ManualLink />));
    const a = host.querySelector<HTMLAnchorElement>("a#manual-link")!;
    expect(a.getAttribute("href")).toBe(MANUAL_HREF);
    expect(a.getAttribute("download")).toBe(MANUAL_FILE);
    expect(a.getAttribute("aria-label")).toContain("user manual");
    expect(a.textContent).toBe("User manual");
  });

  it("the PDF it links to ships in public/ (only a PDF)", () => {
    expect(MANUAL_HREF).toBe("/codegen-agent-user-manual.pdf");      // the file imported above
    expect(pdf.slice(0, 5)).toBe("%PDF-");
  });
});
