import { useEffect, useReducer, useRef, useState } from "react";
import { type Source, watch } from "../api";
import { usd } from "../format";
import { fold, start } from "../live";
import type { Card } from "../types";
import { EvidenceCard } from "./EvidenceCard";
import { Bot } from "./Messages";

type Props = {
  source: Source;
  searchLimit: number;
  costLimit: number;
  /** Set when nothing was spent, for example on a saved example. Shown in place of the spend. */
  spendNote: string | null;
  /** Set on a replay, which can be skipped. */
  onSkip?: () => void;
  onEnd: (how: string) => void;
  /** True for a run with no AI: there are no searches and no spend to show. */
  noAi?: boolean;
  /** True when the evidence comes from a reply the person pasted: pages are opened, nothing is searched. */
  pasted?: boolean;
};

function Column({ side, title, cards }: { side: "for" | "against"; title: string; cards: Card[] }) {
  return (
    <div className={side}>
      <div className="col-head">
        <h3>{title}</h3>
        <span className="label">{cards.length === 1 ? "1 card" : `${cards.length} cards`}</span>
      </div>
      {cards.length === 0 && <p className="empty">Nothing yet.</p>}
      {cards.map((card) => (
        <EvidenceCard key={card.n} card={card} />
      ))}
    </div>
  );
}

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** The app's working message: what it is doing now, every step it took, and the cards as they come in. */
export function Work({ source, searchLimit, costLimit, spendNote, onSkip, onEnd, noAi = false, pasted = false }: Props) {
  const [live, add] = useReducer(fold, undefined, start);
  const [end, setEnd] = useState<string | null>(null);
  const [lost, setLost] = useState(false);
  const ended = useRef(onEnd);
  ended.current = onEnd;

  useEffect(
    () =>
      watch(source, {
        step: add,
        end: (how) => {
          setEnd(how);
          ended.current(how);
        },
        lost: () => setLost(true),
      }),
    [source],
  );
  const side = (name: Card["side"]) => live.cards.filter((card) => card.side === name);
  const background = side("context");
  const running = end === null && !lost;
  const failed = end !== null && end !== "done";
  const manual = noAi || live.manual;
  const found = pasted
    ? `${count(live.cards.length, "quote", "quotes")} found on ${live.cards.length === 1 ? "its page" : "their pages"}, ${count(live.guesses.length, "guess", "guesses")}.`
    : `${count(live.searches, "search", "searches")}, ${count(live.cards.length, "card", "cards")}, ${count(live.guesses.length, "guess", "guesses")}.`;

  return (
    <Bot label={manual ? "No AI" : pasted ? "Checking the reply" : "Looking it up"}>
      {running ? (
        <p className="now" role="status">
          <span className="pulse" aria-hidden="true" />
          <span>{live.now || "Starting"}…</span>
        </p>
      ) : (
        <p className="now">{manual ? "Nothing was looked up, because no AI is set up." : found}</p>
      )}

      <p className="meterline">
        {!manual && (
          <>
            {!pasted && (
              <span>
                Searches {live.searches} of {searchLimit}
              </span>
            )}
            <span>Spend {spendNote ?? `${usd(live.cost)} of ${costLimit.toFixed(2)}`}</span>
          </>
        )}
        {onSkip && running && (
          <button className="linkish" type="button" onClick={onSkip}>
            Skip to the verdict
          </button>
        )}
      </p>

      <details className="steps">
        <summary className="label">Every step, in order · {live.rail.length}</summary>
        <ol tabIndex={0} aria-label="Every step, in order">
          {live.rail.map((line) => (
            <li key={line.n} className={line.tone}>
              <span className="k">{line.key}</span>
              <span>{line.text}</span>
            </li>
          ))}
        </ol>
      </details>

      {(live.cards.length > 0 || live.guesses.length > 0) && (
        <div className="evidence">
          <p className="legend">
            <b>Said</b> is words. <b>Did</b> is an action or a measurement. <b>Paid</b> is money that moved. The line number shows which “must be true” line a card bears on.
          </p>
          <div className="board">
            <Column side="for" title="For" cards={side("for")} />
            <Column side="against" title="Against" cards={side("against")} />
            {background.length > 0 && (
              <div className="context wide">
                <div className="col-head">
                  <h3>Background</h3>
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
        </div>
      )}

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
    </Bot>
  );
}
