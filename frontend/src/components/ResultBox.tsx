import { type FormEvent, useState } from "react";
import { say } from "../api";
import { fullDate } from "../format";
import type { Outcome, Report, TestPlan } from "../types";

type Props = {
  test: TestPlan;
  first: Report["result"];
  save: (number: number) => Promise<{ number: number; outcome: Outcome }>;
};

export function ResultBox({ test, first, save }: Props) {
  const [typed, setTyped] = useState(first.number === null ? "" : String(first.number));
  const [result, setResult] = useState(first);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!/^\d+$/.test(typed.trim())) return setProblem("Type a whole number, zero or more.");
    setBusy(true);
    setProblem(null);
    try {
      setResult(await save(Number(typed.trim())));
    } catch (error) {
      setProblem(say(error));
    } finally {
      setBusy(false);
    }
  }

  const stop = result.outcome === "Stop";
  return (
    <section className="wrap narrow result-wrap no-print">
      <div className="sec-head">
        <h2 className="label">The result</h2>
        <span className="label">On or after {fullDate(test.by)}</span>
      </div>
      <form className="result" onSubmit={submit}>
        <label className="q" htmlFor="count">
          How many {test.out_of ? `of the ${test.out_of} ` : ""}
          {test.measure}?
        </label>
        <div className="answer">
          <input id="count" className="box" inputMode="numeric" autoComplete="off" value={typed} onChange={(event) => setTyped(event.target.value)} />
          <button className="btn" type="submit" disabled={busy || typed.trim() === ""}>
            Check
          </button>
        </div>
      </form>
      {problem && (
        <p className="problem" role="alert">
          {problem}
        </p>
      )}
      {result.outcome && (
        <p className="outcome-line" role="status">
          <span className={stop ? "outcome stop" : "outcome"}>{result.outcome}.</span>
          The rule was written before the test: stop if fewer than {test.stop_below}. {result.number} is {stop ? "" : "not "}fewer than {test.stop_below}.
        </p>
      )}
      <p className="fine">Run the test, then come back and type the number. The rule does not change afterwards.</p>
    </section>
  );
}
