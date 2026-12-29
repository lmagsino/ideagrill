import { useEffect, useMemo, useState } from "react";
import { api, say, streams } from "../api";
import { TOPICS } from "../format";
import type { Example, Report, Status } from "../types";
import { Grill } from "./Grill";
import { Research } from "./Research";
import { ReportView } from "./ReportView";

function Waiting({ problem }: { problem: string | null }) {
  return (
    <section className="wrap narrow">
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
    </section>
  );
}

const SCRIPTED = { label: "Scripted test run", text: "Nothing here was researched. The answers came from a script." };

export function RunPage({ id, view, status }: { id: string; view: string; status: Status | null }) {
  const [run, setRun] = useState<Report | null>(null);
  const [phase, setPhase] = useState<"grill" | "watch" | "report" | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const url = useMemo(() => streams.run(id), [id]);
  const here = `#/run/${encodeURIComponent(id)}`;

  useEffect(() => {
    let current = true;
    setRun(null);
    setPhase(null);
    setProblem(null);
    api.run(id).then(
      (fresh) => {
        if (!current) return;
        setRun(fresh);
        if (fresh.status === "grill") setPhase("grill");
        else setPhase(fresh.status === "done" && view !== "steps" ? "report" : "watch");
      },
      (error) => current && setProblem(say(error)),
    );
    return () => {
      current = false;
    };
  }, [id, view]);

  if (!run || !phase) return <Waiting problem={problem} />;
  if (phase === "grill") return <Grill run={run} of={status?.limits.questions ?? 5} onResearch={() => setPhase("watch")} />;
  if (phase === "report") {
    return <ReportView report={run} note={run.mode === "fake" && status?.mode !== "fake" ? SCRIPTED : null} stepsHref={`${here}/steps`} save={(number) => api.result(id, number)} />;
  }
  return (
    <Research
      url={url}
      searchLimit={status?.limits.searches ?? 10}
      costLimit={status?.limits.cost_report ?? 0.5}
      spendNote={run.mode === "fake" ? "none · scripted run" : null}
      reportHref={`${here}/report`}
      canSkip={false}
    />
  );
}

export function ExamplePage({ slug, view, status }: { slug: string; view: string; status: Status | null }) {
  const [example, setExample] = useState<Example | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const url = useMemo(() => streams.example(slug), [slug]);
  const here = `#/example/${encodeURIComponent(slug)}`;

  useEffect(() => {
    let current = true;
    setExample(null);
    setProblem(null);
    api.example(slug).then(
      (found) => current && setExample(found),
      (error) => current && setProblem(say(error)),
    );
    return () => {
      current = false;
    };
  }, [slug]);

  if (!example) return <Waiting problem={problem} />;
  const note = { label: "Saved example", text: example.note };
  if (view === "report") {
    return <ReportView report={example.report} note={note} stepsHref={here} save={(number) => api.exampleResult(slug, number)} />;
  }
  return (
    <Research url={url} searchLimit={status?.limits.searches ?? 10} costLimit={0} spendNote="none · saved example" reportHref={`${here}/report`} canSkip>
      <p className="inline-note">
        <span className="label">{note.label}</span>
        {note.text} This is a replay of how its report was put together.
      </p>
      <div className="under intro">
        <p className="idea-recap">{example.report.idea}</p>
        <details>
          <summary>The questions it was asked, and the answers</summary>
          <dl>
            {example.report.turns.map((turn) => (
              <div key={turn.n}>
                <dt>
                  {turn.n}. {TOPICS[turn.topic] ?? turn.topic}: {turn.question}
                </dt>
                <dd>{turn.answer}</dd>
                {turn.push && <dt>Push: {turn.push}</dt>}
                {turn.push_answer && <dd>{turn.push_answer}</dd>}
              </div>
            ))}
          </dl>
        </details>
      </div>
    </Research>
  );
}
