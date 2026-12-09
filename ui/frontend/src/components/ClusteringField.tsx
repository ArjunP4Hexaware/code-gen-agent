import { useEffect, useState } from "react";

// post241 (a tester's Feedback suggestion): the data engineer's liquid-clustering
// columns, in place of CLUSTER BY AUTO. One rule per line - "TABLE: COL_A, COL_B" for
// one table, "COL_A, COL_B" for every table that has them. Empty = AUTO everywhere.
// The backend checks each line (POST /api/demo/generation-options answers 400 with
// the reason); the run checks each column against the table's own columns.

export function clusteringLines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line !== "");
}

export function ClusteringField({
  selected,
  maxColumns,
  disabled,
  onApply,
}: {
  selected: string[] | null;
  maxColumns: number | null;
  disabled: boolean;
  // resolves to an error message, or null when the choice was kept
  onApply: (lines: string[] | null) => Promise<string | null>;
}) {
  const saved = (selected ?? []).join("\n");
  const [text, setText] = useState(saved);
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => setText(saved), [saved]);
  const lines = clusteringLines(text);
  const changed = lines.join("\n") !== saved;
  const apply = async (value: string[] | null) => {
    setProblem(await onApply(value));
  };
  return (
    <div className="field" style={{ marginTop: 12 }}>
      <label htmlFor="clustering-columns">Liquid clustering columns (optional)</label>
      <span className="hint" id="clustering-hint">
        Empty: every table keeps CLUSTER BY AUTO. One rule per line:{" "}
        <code>TABLE: COL_A, COL_B</code> for one table, or <code>COL_A, COL_B</code> for
        every table that has those columns
        {maxColumns ? ` - at most ${maxColumns} columns per rule` : ""}. A table a rule
        does not fit keeps AUTO; each feed's flags say which tables got which columns.
      </span>
      <textarea
        id="clustering-columns"
        aria-describedby="clustering-hint"
        rows={Math.max(2, lines.length + 1)}
        style={{ display: "block", width: "100%", fontFamily: "monospace" }}
        value={text}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
      />
      <div style={{ display: "flex", gap: 8, marginTop: 6, flexWrap: "wrap" }}>
        <button
          type="button"
          className="btn"
          disabled={disabled || !changed}
          onClick={() => apply(lines.length ? lines : null)}
        >
          Use these columns
        </button>
        {saved ? (
          <button
            type="button"
            className="btn"
            disabled={disabled}
            onClick={() => {
              setText("");
              void apply(null);
            }}
          >
            Back to AUTO
          </button>
        ) : null}
      </div>
      {problem ? (
        <div className="note-line" role="alert" style={{ marginTop: 6 }}>
          {problem}
        </div>
      ) : saved && !changed ? (
        <span className="hint" role="status">
          The next run clusters on these columns where they apply.
        </span>
      ) : null}
    </div>
  );
}
