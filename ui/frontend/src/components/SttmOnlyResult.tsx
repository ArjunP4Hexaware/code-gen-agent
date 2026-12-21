import { sttmOnlyFileUrl, type SttmOnlyResult } from "../api";

// post267: the result of an STTM-only run (an EDH / BSL STTM, no FRD): how many target
// tables were written / held back for answers, and its DDL + log as downloads. A held
// table's questions are the page's needs-answers list (answered there and re-run).
// post268: + the load draft (the source query per table, every unstated part OPEN)
function fileKind(name: string): string {
  if (name.endsWith(".md")) return "Log - what was read, written and asked";
  if (name.endsWith(".sql")) return "Load draft - for review, not runnable until every OPEN is filled";
  return "Target DDL";
}

export function SttmOnlyResultBlock({ result }: { result: SttmOnlyResult }) {
  const { read, written, held } = result.tables;
  const ddl = result.files.filter((f) => f.name.endsWith(".txt"));
  return (
    <div className="sttm-only-result" aria-label="target DDL" style={{ marginTop: 10 }}>
      <p style={{ margin: "0 0 6px 0" }}>
        <strong>{written}</strong> of {read} target table{read === 1 ? "" : "s"} written
        {held ? <>, <strong>{held}</strong> held back for answers (below)</> : null}.
        {ddl.length === 0 ? " No DDL yet - answer the questions below and re-run." : null}
      </p>
      <ul className="doc-rows">
        {result.files.map((f) => (
          <li key={f.name} className="doc-row chosen">
            <span className="doc-row-main">
              <span className="doc-row-kind">
                {fileKind(f.name)}
              </span>
              <span className="doc-row-name" title={f.name}><code>{f.name}</code></span>
            </span>
            <span className="doc-row-actions">
              <a className="btn" href={sttmOnlyFileUrl(f.name)} download={f.name}>Download</a>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
