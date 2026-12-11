import { useCallback, useEffect, useState } from "react";
import { api, type UsageReport } from "../api";
import { ErrorCard } from "../components/ErrorCard";
import { StatTile } from "../components/StatTile";

/* post252: how the App is used - one record per run (ui/backend/usage.py). A usage
   admin sees everyone's runs; anyone else only the runs they started. Runs from
   before the records began are not counted (the page says since when). */

const OUTCOME_WORDS: Record<string, string> = {
  PASS: "Completed",
  PASS_WITH_OPEN_INPUTS: "Completed, inputs open",
  NEEDS_ANSWERS: "Needs answers",
  GATE_FAIL: "Stopped by a check",
  CRASHED: "Crashed",
  FAIL: "Failed",
  failed: "Failed",
  done: "Done",
  needs_answers: "Needs answers",
};

const KIND_WORDS: Record<string, string> = { new: "New run", rerun: "Re-run with answers" };

function day(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso);
  return isNaN(d.getTime()) ? iso : d.toLocaleDateString(undefined, { dateStyle: "medium", timeZone: "UTC" });
}

function stamp(iso: string): string {
  const d = new Date(iso);
  return isNaN(d.getTime()) ? "" : d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

const money = (v: number | null | undefined) => (v == null ? "-" : `$${v.toFixed(2)}`);

export function UsagePage() {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [report, setReport] = useState<UsageReport | null>(null);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(async (f: string, t: string) => {
    try {
      setReport(await api.usage(f || undefined, t || undefined));
      setError(null);
    } catch (err) {
      setError(err);
    }
  }, []);

  useEffect(() => {
    void load("", "");
  }, [load]);

  const everyone = report?.scope === "all";
  const t = report?.totals;

  return (
    <div className="landing">
      <div className="landing-head">
        <h1 className="landing-title">Usage</h1>
        <p className="landing-lead">
          {report === null
            ? "How the agent is used: runs, outcomes, time and model cost."
            : everyone
              ? "Everyone's runs: how the agent is used, by week and by person."
              : "Your runs: how you have used the agent, by week."}
          {report?.counting_since ? ` Runs are counted since ${day(report.counting_since)}.` : ""}
        </p>
      </div>

      <section className="card" aria-label="Date range">
        <form
          className="usage-filter"
          onSubmit={(e) => {
            e.preventDefault();
            void load(from, to);
          }}
        >
          <label>
            From
            <input className="fb-input" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
          </label>
          <label>
            To
            <input className="fb-input" type="date" value={to} onChange={(e) => setTo(e.target.value)} />
          </label>
          <button type="submit" className="btn">
            Show
          </button>
        </form>
      </section>

      {error ? (
        <ErrorCard error={error} title="The usage figures could not be loaded." />
      ) : report === null || !t ? (
        <div className="loading-card" aria-busy="true" aria-label="loading">
          <span className="spinner" />
          <span>Loading the usage figures…</span>
        </div>
      ) : t.runs === 0 ? (
        <section className="card">
          <p className="card-sub">
            {report.counting_since
              ? "No runs in this range."
              : "No runs counted yet - each run is counted from when it ends."}
          </p>
        </section>
      ) : (
        <>
          <div className="tiles">
            <StatTile label="Runs" value={t.runs} hint={`${t.live_runs} with the live model`} />
            {everyone ? <StatTile label="People" value={t.users} /> : null}
            <StatTile label="Completed" value={t.completed} />
            <StatTile label="Needed answers" value={t.needs_answers} tone={t.needs_answers ? "warn" : undefined} />
            <StatTile label="Failed" value={t.failed} tone={t.failed ? "bad" : undefined} />
            <StatTile
              label="Model cost"
              value={money(t.cost_usd)}
              hint={t.runs_with_cost ? `median ${money(t.median_cost_usd)} a live run` : "no live runs"}
            />
            <StatTile
              label="Typical run"
              value={t.median_minutes == null ? "-" : `${t.median_minutes} min`}
              hint="median, not counting time spent answering"
            />
            {report.feedback ? (
              <StatTile label="Feedback" value={report.feedback.total} hint={`${report.feedback.open} open`} />
            ) : null}
          </div>

          <section className="card" aria-label="By week">
            <div className="card-head">
              <h2>By week</h2>
            </div>
            <div className="usage-table-wrap">
              <table className="data">
                <thead>
                  <tr>
                    <th>Week of</th>
                    <th className="num">Runs</th>
                    {everyone ? <th className="num">People</th> : null}
                    <th className="num">Completed</th>
                    <th className="num">Failed</th>
                    <th className="num">Cost</th>
                  </tr>
                </thead>
                <tbody>
                  {report.weeks.map((w) => (
                    <tr key={w.week}>
                      <td>{day(w.week)}</td>
                      <td className="num">{w.runs}</td>
                      {everyone ? <td className="num">{w.users}</td> : null}
                      <td className="num">{w.completed}</td>
                      <td className="num">{w.failed}</td>
                      <td className="num">{money(w.cost_usd)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {everyone ? (
            <section className="card" aria-label="By person">
              <div className="card-head">
                <h2>By person</h2>
              </div>
              <div className="usage-table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Person</th>
                      <th className="num">Runs</th>
                      <th className="num">Completed</th>
                      <th className="num">Failed</th>
                      <th className="num">Cost</th>
                      <th>Last run</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.users.map((u) => (
                      <tr key={u.user}>
                        <td className="usage-user">{u.user}</td>
                        <td className="num">{u.runs}</td>
                        <td className="num">{u.completed}</td>
                        <td className="num">{u.failed}</td>
                        <td className="num">{money(u.cost_usd)}</td>
                        <td>{stamp(u.last_active)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          ) : null}

          <section className="card" aria-label="Outcomes">
            <div className="card-head">
              <h2>Outcomes</h2>
            </div>
            <ul className="usage-list">
              {Object.entries(report.statuses).map(([k, n]) => (
                <li key={k}>
                  {OUTCOME_WORDS[k] ?? k}: {n}
                </li>
              ))}
              {Object.entries(report.kinds).map(([k, n]) => (
                <li key={`kind-${k}`}>
                  {KIND_WORDS[k] ?? k}: {n}
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
