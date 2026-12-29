import { useEffect, useState } from "react";
import { api, say } from "../api";
import type { Example, Report, Status } from "../types";
import { ReportView } from "./ReportView";

function Waiting({ problem }: { problem: string | null }) {
  return (
    <div className="col thread">
      {problem ? (
        <div className="problem" role="alert">
          <p>{problem}</p>
          <a className="btn ghost" href="#/">
            Back to the start
          </a>
        </div>
      ) : (
        <p className="thinking" role="status">
          <span className="pulse" aria-hidden="true" />
          Opening…
        </p>
      )}
    </div>
  );
}

const SCRIPTED = { label: "Scripted test run", text: "Nothing here was researched. The answers came from a script." };
const PASTED = {
  label: "Pasted reply",
  text: "The evidence came from an AI chat's reply that you pasted. This app opened each page and kept only the quotes it found there. Whether a quote proves its claim is yours to judge.",
};
const NO_AI = { label: "No AI", text: "Nothing was looked up. This report rests on your own answers only." };

function useLoaded<T>(load: () => Promise<T>, key: string): { found: T | null; problem: string | null } {
  const [found, setFound] = useState<T | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  useEffect(() => {
    let current = true;
    setFound(null);
    setProblem(null);
    load().then(
      (value) => current && setFound(value),
      (error) => current && setProblem(say(error)),
    );
    return () => {
      current = false;
    };
    // The loader is rebuilt on every draw. The key says when there is something new to load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return { found, problem };
}

/** The one-page report of a finished run, for reading, copying and printing. */
export function RunReport({ id, status }: { id: string; status: Status | null }) {
  const { found, problem } = useLoaded<Report>(() => api.run(id), id);
  const here = `#/run/${encodeURIComponent(id)}`;

  // The report exists only once the run is done. Until then its conversation is the place to be.
  useEffect(() => {
    if (found && found.status !== "done") window.location.replace(here);
  }, [found, here]);

  if (!found || found.status !== "done") return <Waiting problem={problem} />;
  let note = null;
  if (found.mode === "rules") note = NO_AI;
  else if (found.mode === "pasted") note = PASTED;
  else if (found.mode === "fake" && status?.mode !== "fake") note = SCRIPTED;
  return <ReportView report={found} note={note} backHref={here} save={(number) => api.result(id, number)} />;
}

export function ExampleReport({ slug }: { slug: string }) {
  const { found, problem } = useLoaded<Example>(() => api.example(slug), slug);
  if (!found) return <Waiting problem={problem} />;
  return (
    <ReportView
      report={found.report}
      note={{ label: "Saved example", text: found.note }}
      backHref={`#/example/${encodeURIComponent(slug)}`}
      save={(number) => api.exampleResult(slug, number)}
    />
  );
}
