import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { LayoutQuestion } from "../api";
import { LeftEmptyPrompt, leftEmptyAgain, questionId } from "./LeftEmptyPrompt";

function q(document: LayoutQuestion["document"], key: string, title?: string): LayoutQuestion {
  return { document, key, sheet: null, layer: null, role: "", reason: "", header: [],
           candidates: [], kind: "text", title };
}

const two = [q("frd", "feeds[0].delimiter", "Delimiter"),
             q("run", "run.environment.storage_account", "Storage account")];

describe("left empty last time (post255)", () => {
  it("asks once only when EVERY open question was left empty", () => {
    const ids = two.map(questionId);
    expect(leftEmptyAgain(two, ids)).toBe(true);
    expect(leftEmptyAgain(two, ids.slice(0, 1))).toBe(false);     // one is new: full list
    expect(leftEmptyAgain(two, [])).toBe(false);
    expect(leftEmptyAgain(two, undefined)).toBe(false);
    expect(leftEmptyAgain([], ids)).toBe(false);
  });

  it("a question is the same one only for the same document and key", () => {
    expect(questionId(two[0])).toBe("frd:feeds[0].delimiter");
    expect(leftEmptyAgain([q("sttm", "feeds[0].delimiter")], ["frd:feeds[0].delimiter"]))
      .toBe(false);
  });

  it("lists what was left empty and offers keep / answer", () => {
    const html = renderToStaticMarkup(
      <LeftEmptyPrompt questions={two} onKeep={() => {}} onAnswer={() => {}} />);
    expect(html).toContain("you left these 2 empty");
    expect(html).toContain("<li>Delimiter</li>");
    expect(html).toContain("<li>Storage account</li>");
    expect(html).toContain("Keep them empty");
    expect(html).toContain("Answer them");
  });

  it("speaks of one question in the singular, its key when it has no title", () => {
    const html = renderToStaticMarkup(
      <LeftEmptyPrompt questions={[q("frd", "feeds[0].frequency")]} onKeep={() => {}}
                       onAnswer={() => {}} />);
    expect(html).toContain("you left this empty");
    expect(html).toContain("<li>feeds[0].frequency</li>");
    expect(html).toContain("Keep it empty");
  });
});
