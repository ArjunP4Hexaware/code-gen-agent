import { useState } from "react";
import { api, type SttmWorkbook } from "../api";
import { Icon } from "./Icons";

// post245 (docs/acfc/MULTI_STTM_DESIGN.md): one FRD mapped by several STTMs. The
// further STTMs of the run, each removable, and a picker to add one; the run then
// writes ONE combined IIG + DDL named after the FRD. None = today's one-STTM run.
export function MoreSttms({ sttm, more, disabled, onChanged }: {
  sttm: string | null;
  more: string[];
  disabled: boolean;
  onChanged: () => void;
}) {
  const [choices, setChoices] = useState<SttmWorkbook[] | null>(null);
  const [picking, setPicking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!sttm) return null;
  const taken = new Set([sttm, ...more]);
  const options = (choices ?? []).filter((w) => w.kind === "sttm" && !taken.has(w.name));

  const open = () => {
    setPicking(true);
    setError(null);
    setChoices(null);
    api.demoWorkbooks().then((r) => setChoices(r.workbooks)).catch(() => setChoices([]));
  };
  const act = async (call: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await call();
      setPicking(false);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {more.map((name) => (
        <li key={name} className="doc-row chosen">
          <span className="doc-row-icon"><Icon name="sheet" size={26} /></span>
          <span className="doc-row-main">
            <span className="doc-row-kind">Another STTM for this FRD</span>
            <span className="doc-row-name" title={name}><code>{name}</code></span>
          </span>
          <span className="doc-row-actions">
            <button className="link-btn" disabled={disabled || busy}
                    onClick={() => void act(() => api.removeMoreSttm(name))}
                    title="Run without this STTM">
              Remove
            </button>
          </span>
        </li>
      ))}
      <li className="doc-row empty-doc">
        <span className="doc-row-icon"><Icon name="sheet" size={26} /></span>
        <span className="doc-row-main">
          <span className="doc-row-kind">More STTMs for this FRD · optional</span>
          {picking ? (
            choices === null ? (
              <span className="doc-row-name none">Loading the workbooks…</span>
            ) : options.length === 0 ? (
              <span className="doc-row-name none">No other STTM workbook in the input folders</span>
            ) : (
              <select aria-label="Another STTM for this FRD" defaultValue="" disabled={busy}
                      onChange={(e) => {
                        const name = e.target.value;
                        if (name) void act(() => api.addMoreSttm(name));
                      }}>
                <option value="" disabled>Choose an STTM…</option>
                {options.map((w) => <option key={w.name} value={w.name}>{w.name}</option>)}
              </select>
            )
          ) : (
            <span className="doc-row-note">
              When one FRD is mapped by several STTMs, add them here: the run reads each
              and writes one IIG and one DDL, named after the FRD.
            </span>
          )}
          {error ? <span className="hint" role="alert">{error}</span> : null}
        </span>
        <span className="doc-row-actions">
          {picking ? (
            <button className="link-btn" disabled={busy} onClick={() => setPicking(false)}>
              Cancel
            </button>
          ) : (
            <button className="link-btn" disabled={disabled || busy} onClick={open}>
              Add an STTM…
            </button>
          )}
        </span>
      </li>
    </>
  );
}
