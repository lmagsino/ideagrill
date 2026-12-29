import { type ReactNode, useEffect, useReducer, useRef, useState } from "react";
import { watch } from "../api";
import { EvidenceCard } from "../components/EvidenceCard";
import { usd } from "../format";
import { fold, start } from "../live";
import type { Card } from "../types";

type Props = {
  url: (after: number) => string;
  searchLimit: number;
  costLimit: number;
  /** Set when nothing was spent, for example on a saved example. Shown in place of the spend. */
  spendNote: string | null;
  reportHref: string;
  canSkip: boolean;
  children?: ReactNode;
};

function share(part: number, whole: number): string {
  return `${Math.min(100, whole > 0 ? (part / whole) * 100 : 0)}%`;
}

function Column({ side, title, cards }: { side: "for" | "against"; title: string; cards: Card[] }) {
  return (
    <div className={side}>
      <div className="col-head">
        <h2>{title}</h2>
        <span className="label">{cards.length === 1 ? "1 card" : `${cards.length} cards`}</span>
      </div>
      {cards.length === 0 && <p className="empty">Nothing yet.</p>}
      {cards.map((card) => (
        <EvidenceCard key={card.n} card={card} />
      ))}
    </div>
  );
}

export function Research({ url, searchLimit, costLimit, spendNote, reportHref, canSkip, children }: Props) {
  const [live, add] = useReducer(fold, undefined, start);
  const [end, setEnd] = useState<string | null>(null);
  const [lost, setLost] = useState(false);
  const [open] = useState(() => window.matchMedia("(min-width: 56.01rem)").matches);
  const log = useRef<HTMLOListElement>(null);
  const follow = useRef(true);

  useEffect(() => watch(url, { step: add, end: setEnd, lost: () => setLost(true) }), [url]);

  // The log follows the newest step unless the person has scrolled up to read.
  useEffect(() => {
    const list = log.current;
    if (list && follow.current) list.scrollTop = list.scrollHeight;
  }, [live.rail.length]);

  const side = (name: Card["side"]) => live.cards.filter((card) => card.side === name);
  const background = side("context");
  const running = end === null && !lost;
  const failed = end !== null && end !== "done";

  return (
    <section className="looking">
      <div className="wrap">
        <div className="sec-head">
          <h1 className="label">Looking it up</h1>
          <span className="label">
            {live.cards.length} {live.cards.length === 1 ? "card" : "cards"} · {live.guesses.length} {live.guesses.length === 1 ? "guess" : "guesses"}
            {canSkip && running && (
              <>
                {" · "}
                <a href={reportHref}>Skip to the report</a>
              </>
            )}
          </span>
        </div>
        {children}

        <div className="research">
          <aside className="rail" aria-label="Progress">
            {running && (
              <p className="now" role="status">
                <span className="pulse" aria-hidden="true" />
                <span>{live.now || "Starting"}…</span>
              </p>
            )}
            <div className="meter">
              <div>
                <div className="meter-row">
                  <span>Searches</span>
                  <span>
                    {live.searches} of {searchLimit}
                  </span>
                </div>
                <div className="track">
                  <i style={{ width: share(live.searches, searchLimit) }} />
                </div>
              </div>
              <div>
                <div className="meter-row">
                  <span>Spend</span>
                  <span>{spendNote ?? `${usd(live.cost)} of ${costLimit.toFixed(2)}`}</span>
                </div>
                {spendNote === null && (
                  <div className="track">
                    <i style={{ width: share(live.cost, costLimit) }} />
                  </div>
                )}
              </div>
            </div>
            <details className="steps" open={open}>
              <summary className="label">Every step, in order · {live.rail.length}</summary>
              <ol
                ref={log}
                onScroll={(event) => {
                  const list = event.currentTarget;
                  follow.current = list.scrollHeight - list.scrollTop - list.clientHeight < 40;
                }}
              >
                {live.rail.map((line) => (
                  <li key={line.n} className={line.tone}>
                    <span className="k">{line.key}</span>
                    <span>{line.text}</span>
                  </li>
                ))}
              </ol>
            </details>
          </aside>

          <div>
            <p className="legend">
              <b>Said</b> is words. <b>Did</b> is an action or a measurement. <b>Paid</b> is money that moved. The line number shows which “must be true” line a card bears on.
            </p>
            <div className="board">
              <Column side="for" title="For" cards={side("for")} />
              <Column side="against" title="Against" cards={side("against")} />

              {background.length > 0 && (
                <div className="context wide">
                  <div className="col-head">
                    <h2>Background</h2>
                    <span className="label">On neither side</span>
                  </div>
                  <div className="board">
                    {background.map((card) => (
                      <EvidenceCard key={card.n} card={card} />
                    ))}
                  </div>
                </div>
              )}

              {live.guesses.length > 0 && (
                <div className="guesses wide rise">
                  <p className="label">Guesses · no source, so not evidence</p>
                  <ul>
                    {live.guesses.map((guess) => (
                      <li key={guess}>{guess}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {lost && (
              <div className="problem" role="alert">
                <p>The connection to the app's server dropped. Reload this page to pick up where it left off.</p>
              </div>
            )}
            {failed && (
              <div className="problem" role="alert">
                <p>{live.stopped ?? "This run stopped before it finished."}</p>
                <a className="btn ghost" href="#/">
                  Start again
                </a>
              </div>
            )}
          </div>
        </div>
      </div>

      {end === "done" && (
        <div className="ready rise" role="status">
          <div className="wrap ready-in">
            <p>
              <span className="label">Report ready</span>
              <span className="ready-verdict">{live.verdict ? `${live.verdict}.` : "Done."}</span>
            </p>
            <a className="btn" href={reportHref}>
              Read the report <span aria-hidden="true">→</span>
            </a>
          </div>
        </div>
      )}
    </section>
  );
}
