import type { LayoutQuestion } from "../api";

/* post255: the last "Proceed with unresolved" on these same documents left every open
   question empty. Instead of the same wall of questions again, ask once: keep them empty
   (the same as Proceed - blank and flagged) or answer them (the full list). */

export function questionId(q: LayoutQuestion): string {
  return `${q.document}:${q.key}`;
}

/** True when the backend says every open question was left empty last time. */
export function leftEmptyAgain(questions: LayoutQuestion[], leftEmpty: string[] | undefined): boolean {
  if (!questions.length || !leftEmpty?.length) return false;
  const ids = new Set(leftEmpty);
  return questions.every((q) => ids.has(questionId(q)));
}

export function LeftEmptyPrompt({ questions, onKeep, onAnswer }: {
  questions: LayoutQuestion[];
  onKeep: () => void;
  onAnswer: () => void;
}) {
  const n = questions.length;
  return (
    <section className="question-card" data-testid="left-empty-prompt"
             aria-label="Left empty last time">
      <div className="question-card-head">
        <strong>
          Last time you ran these documents, you left {n === 1 ? "this" : `these ${n}`} empty
        </strong>
      </div>
      <ul className="hint" style={{ margin: "4px 0 0 0", paddingLeft: 18 }}>
        {questions.map((q) => (
          <li key={questionId(q)}>{q.title || q.key}</li>
        ))}
      </ul>
      <p className="hint" style={{ marginTop: 8 }}>
        Keep {n === 1 ? "it" : "them"} empty to go on as before: the cells stay blank and
        flagged in the outputs. Or answer {n === 1 ? "it" : "them"} now.
      </p>
      <div className="decision-row" style={{ marginTop: 8, flexWrap: "wrap" }}>
        <button className="btn primary" onClick={onKeep}
                title="Go on with these read as empty (gate-flagged), as last time">
          Keep {n === 1 ? "it" : "them"} empty
        </button>
        <button className="btn" onClick={onAnswer}
                title="Show the questions and answer them">
          Answer {n === 1 ? "it" : "them"}
        </button>
      </div>
    </section>
  );
}
