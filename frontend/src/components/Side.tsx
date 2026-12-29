import { type RefObject } from "react";
import type { ExampleSummary, PastRun } from "../types";
import { Mark } from "./Messages";

function says(run: PastRun): string {
  if (run.status === "done") return run.result_outcome ? `${run.verdict} · test: ${run.result_outcome}` : (run.verdict ?? "Done");
  if (run.status === "grill") return "Questions not finished";
  if (run.status === "failed") return "Stopped";
  return "Working";
}

type Props = {
  /** The route, such as "run/abc" or "example/slug", to mark the open conversation. */
  here: string;
  runs: PastRun[] | null;
  examples: ExampleSummary[];
  /** False where no idea can be started or kept, so the list of the person's own ideas is left out. */
  own: boolean;
  /** The heading over the person's own ideas, which says where they are kept. */
  ownTitle: string;
  /** Given on the public copy, where the list lives in the browser and the person can remove it. */
  onForget?: () => void;
  theme: string;
  onTheme: () => void;
  /** On a phone the list is a drawer. */
  drawer: boolean;
  open: boolean;
  onClose: () => void;
  closeButton: RefObject<HTMLButtonElement | null>;
};

export function Side({ here, runs, examples, own, ownTitle, onForget, theme, onTheme, drawer, open, onClose, closeButton }: Props) {
  const current = (route: string) => (here === route || here.startsWith(`${route}/`) ? "page" : undefined);
  return (
    <aside className={open ? "side open" : "side"} inert={drawer && !open} aria-label="Ideas">
      <div className="side-top">
        <a className="brand" href="#/">
          <Mark />
          Idea Grill
        </a>
        <button className="icon close" type="button" ref={closeButton} onClick={onClose} aria-label="Close the list">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M6 6l12 12M18 6 6 18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
          </svg>
        </button>
      </div>

      <a className="new" href="#/" aria-current={here === "" ? "page" : undefined}>
        New idea <span aria-hidden="true">+</span>
      </a>

      <nav aria-label="Conversations">
        {own && (
          <div>
            <h2 className="label">{ownTitle}</h2>
            {runs && runs.length === 0 && <p className="none">Nothing yet. Your grilled ideas will show here.</p>}
            <ul>
              {(runs ?? []).map((run) => (
                <li key={run.id}>
                  <a href={`#/run/${encodeURIComponent(run.id)}`} aria-current={current(`run/${run.id}`)}>
                    <span className="what">{run.idea}</span>
                    <span className="says">{says(run)}</span>
                  </a>
                </li>
              ))}
            </ul>
            {onForget && runs && runs.length > 0 && (
              <p className="none">
                <button className="linkish" type="button" onClick={onForget}>
                  Remove them from this browser
                </button>
              </p>
            )}
          </div>
        )}
        {examples.length > 0 && (
          <div>
            <h2 className="label">Saved examples</h2>
            <ul>
              {examples.map((example) => (
                <li key={example.slug}>
                  <a href={`#/example/${encodeURIComponent(example.slug)}`} aria-current={current(`example/${example.slug}`)}>
                    <span className="what">{example.title}</span>
                    <span className="says">{example.verdict}</span>
                  </a>
                </li>
              ))}
            </ul>
          </div>
        )}
      </nav>

      <div className="side-foot">
        <span>Never a score. Never a prediction.</span>
        <button className="btn ghost" type="button" onClick={onTheme} aria-label="Switch between light and dark">
          {theme === "dark" ? "Light" : "Dark"}
        </button>
      </div>
    </aside>
  );
}
