import { useRef, useState } from "react";
import { usePrintFit } from "../components/fit";
import { ResultBox } from "../components/ResultBox";
import { Sheet } from "../components/Sheet";
import { seconds, TOPICS, usd } from "../format";
import { reportText } from "../reportText";
import type { Outcome, Report } from "../types";

type Props = {
  report: Report;
  note: { label: string; text: string } | null;
  backHref: string;
  save: (number: number) => Promise<{ number: number; outcome: Outcome }>;
};

function totals(report: Report): string {
  if (report.mode === "example") return "Saved example. No AI call was made and nothing was spent.";
  if (report.mode === "fake") return "Scripted run. No AI call was made and nothing was spent.";
  if (report.mode === "rules") return "No AI was used. Nothing was looked up and nothing was spent.";
  if (report.mode === "pasted") return "This app called no AI and spent nothing. The evidence came from a reply you pasted; each quote shown was found on its page.";
  const { searches, ms, input_tokens, output_tokens, cost } = report.totals;
  return `${searches} searches · ${seconds(ms)} of AI time · ${(input_tokens + output_tokens).toLocaleString("en-US")} tokens · ${usd(cost)}`;
}

export function ReportView({ report, note, backHref, save }: Props) {
  const [copy, setCopy] = useState("Copy");
  const paper = useRef<HTMLDivElement>(null);
  const tight = usePrintFit(paper, report);

  async function copyText() {
    try {
      await navigator.clipboard.writeText(reportText(report));
      setCopy("Copied");
    } catch {
      setCopy("Could not copy");
    }
    window.setTimeout(() => setCopy("Copy"), 2500);
  }

  return (
    <>
      <section className="wrap narrow report">
        <div className="sec-head">
          <h1 className="label">The report</h1>
          <span className="tools">
            <button className="btn ghost" type="button" onClick={copyText} aria-live="polite">
              {copy}
            </button>
            <button className="btn ghost" type="button" onClick={() => window.print()}>
              Print
            </button>
          </span>
        </div>
        {note && (
          <p className="inline-note no-print">
            <span className="label">{note.label}</span>
            {note.text}
          </p>
        )}

        <div className="sheet-box screen">
          <Sheet report={report} />
        </div>
        {/* The copy that gets printed. It is laid out for paper, so it can be measured and made to fit one page. */}
        <div className={tight ? "sheet-box paper tight" : "sheet-box paper"} ref={paper} aria-hidden="true">
          <Sheet report={report} tight={tight} />
        </div>

        <div className="under no-print">
          <details>
            <summary>The questions and the answers</summary>
            <dl>
              {report.turns.map((turn) => (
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
          <p className="totals">{totals(report)}</p>
          <p>
            <a href={backHref}>Back to the conversation and every step it took</a>
          </p>
        </div>
      </section>

      {report.test && <ResultBox test={report.test} first={report.result} save={save} />}
    </>
  );
}
