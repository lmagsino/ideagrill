import { useEffect, useState } from "react";
import { api, say } from "../api";
import { fullDate } from "../format";
import type { PastRun } from "../types";

function says(run: PastRun): string {
  if (run.status === "done") return run.result_outcome ? `${run.verdict} · test: ${run.result_outcome}` : (run.verdict ?? "Done");
  if (run.status === "grill") return "Questions not finished";
  if (run.status === "failed") return "Stopped";
  return "Research running";
}

export function Past() {
  const [runs, setRuns] = useState<PastRun[] | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    let current = true;
    api.runs().then(
      (list) => current && setRuns(list),
      (error) => current && setProblem(say(error)),
    );
    return () => {
      current = false;
    };
  }, []);

  return (
    <section className="wrap narrow past">
      <div className="sec-head">
        <h1 className="label">Past reports</h1>
        <span className="label">Kept on this computer only</span>
      </div>
      {problem && (
        <p className="problem" role="alert">
          {problem}
        </p>
      )}
      {runs && runs.length === 0 && (
        <p className="empty">
          No reports yet. <a href="#/">Grill an idea</a> and it will show here.
        </p>
      )}
      <ul>
        {(runs ?? []).map((run) => (
          <li key={run.id}>
            <a href={`#/run/${encodeURIComponent(run.id)}`}>
              <span className="when">{fullDate(run.created_at)}</span>
              <span className="what">{run.idea}</span>
              <span className="says">{says(run)}</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}
