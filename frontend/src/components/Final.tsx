import { safeUrl } from "../format";
import type { Outcome, Report } from "../types";
import { Bot } from "./Messages";
import { Paste } from "./Paste";
import { ResultBox } from "./ResultBox";
import { TestBox } from "./Sheet";

type Props = {
  report: Report;
  reportHref: string;
  /** Hidden where no new idea can be started. */
  again: boolean;
  save: (number: number) => Promise<{ number: number; outcome: Outcome }>;
  /** Given where a reply from an AI chat may be pasted: only for a run made with no AI set up. */
  paste?: { run: string; onPasted: () => void };
};

/** The last message of a run: the verdict, what is not known, the one test, and where to type the result. */
export function Final({ report, reportHref, again, save, paste }: Props) {
  const lookups = (report.notes.lookups ?? []).filter((lookup) => safeUrl(lookup.url));
  const unread = (report.notes.unread ?? []).filter((item) => safeUrl(item.url));
  return (
    <>
      <Bot label="Verdict">
        <p className="verdict-text">{report.verdict}.</p>
        <p className="reason">{report.reason}</p>

        {report.unknowns.length > 0 && (
          <>
            <h3 className="sub">What this does not know</h3>
            <ul className="plain">
              {report.unknowns.map((unknown) => (
                <li key={unknown}>{unknown}</li>
              ))}
            </ul>
          </>
        )}

        <div className="sheet-box">
          <TestBox report={report} />
        </div>
        {report.test && (
          <p className="small">
            The test aims at line {report.test.aims_at} of what must be true: {report.test.aims_at_text}
          </p>
        )}

        {lookups.length > 0 && (
          <div className="lookups">
            <h3 className="sub">Look it up yourself</h3>
            <p className="small">Nothing was looked up for you. Each line opens a web search in a new tab. Read both sides before you spend.</p>
            <ul>
              {lookups.map((lookup) => (
                <li key={lookup.angle}>
                  <a href={lookup.url} target="_blank" rel="noopener noreferrer">
                    {lookup.label} ↗<span className="sr"> (opens a web search in a new tab)</span>
                  </a>
                  <span className="query">{lookup.query}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {unread.length > 0 && (
          <div className="lookups">
            <h3 className="sub">Could not check</h3>
            <p className="small">These pages would not open for this app, so their quotes were never checked and count as guesses. Open each one and look for the words yourself.</p>
            <ul>
              {unread.map((item) => (
                <li key={item.url + item.quote}>
                  <a href={item.url} target="_blank" rel="noopener noreferrer">
                    {item.claim} ↗<span className="sr"> (opens in a new tab)</span>
                  </a>
                  <span className="query">“{item.quote}”</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {paste && <Paste run={paste.run} again={report.mode === "pasted"} onPasted={paste.onPasted} />}

        <p className="actions">
          <a className="btn" href={reportHref}>
            Open the full report <span aria-hidden="true">→</span>
          </a>
          {again && (
            <a className="btn ghost" href="#/">
              Grill another idea
            </a>
          )}
        </p>
      </Bot>
      {report.test && <ResultBox test={report.test} first={report.result} save={save} />}
    </>
  );
}
