import type { ReactNode } from "react";
import { brief, daysBetween, fullDate, numbers, safeUrl, shortDay, sourceLabel, spendLimit, standing, stopRule } from "../format";
import type { Card, Cell, Report } from "../types";

type ByNumber = Map<number, Card>;
type Cut = (text: string, max: number) => string;

// Used only for the paper copy of a report too long for one page: the longest each passage may be, in characters.
// With these, a report at its largest (8 cards, 5 options, 5 findings, 6 guesses) prints on one page. The screen shows everything.
const PAPER = { idea: 160, reason: 240, unknown: 120, todo: 170, measure: 60, line: 60, name: 30, cell: 60, finding: 110, claim: 95, quote: 130, guess: 80 };

function Source({ url, children }: { url: string; children: ReactNode }) {
  const safe = safeUrl(url);
  if (!safe) return <span>{children}</span>;
  return (
    <a href={safe} target="_blank" rel="noopener noreferrer">
      {children}
      <span className="sr"> (opens in a new tab)</span>
    </a>
  );
}

/** A small card number. It opens that card's real source. */
function Ref({ n, cards }: { n: number | null; cards: ByNumber }) {
  if (!n) return null;
  const card = cards.get(n);
  const url = card ? safeUrl(card.url) : null;
  return (
    <sup>
      {card && url ? (
        <a href={url} target="_blank" rel="noopener noreferrer" aria-label={`Card ${n}, ${card.domain}, opens in a new tab`}>
          {n}
        </a>
      ) : (
        <span>{n}</span>
      )}
    </sup>
  );
}

const OTHERS_ON_PAPER = 10;

// The site name, then the rest of the address. On paper only the site name is printed.
function Address({ url }: { url: string }) {
  const label = sourceLabel(url);
  const slash = label.indexOf("/");
  if (slash < 0) return <>{label}</>;
  return (
    <>
      {label.slice(0, slash)}
      <span className="path">{label.slice(slash)}</span>
    </>
  );
}

function FieldCell({ label, value, cards, cut }: { label: string; value: Cell; cards: ByNumber; cut: Cut }) {
  return (
    <td data-label={label} className={value.card ? undefined : "missing"}>
      <span>
        {cut(value.text, PAPER.cell)}
        <Ref n={value.card} cards={cards} />
      </span>
    </td>
  );
}

function Evidence({ side, title, cards, cut }: { side: "for" | "against"; title: string; cards: Card[]; cut: Cut }) {
  return (
    <div className={side}>
      <p className="label ev-head">
        {title} · {cards.length}
      </p>
      <ol className="ev">
        {cards.length === 0 && (
          <li>
            <span className="n" />
            <div>Nothing found.</div>
          </li>
        )}
        {cards.map((card) => (
          <li key={card.n}>
            <span className="n">{card.n}</span>
            <div>
              <span className="tag">{card.tag}</span> <b>{cut(card.claim, PAPER.claim)}</b> <q>{cut(card.quote, PAPER.quote)}</q>{" "}
              <Source url={card.url}>{card.domain} ↗</Source>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** The one test: what to do, the most to spend, the date, and the number that means stop. */
export function TestBox({ report, cut = (text) => text }: { report: Report; cut?: Cut }) {
  const test = report.test;
  if (!test) return null;
  const rule = stopRule({ ...test, measure: cut(test.measure, PAPER.measure) });
  const limit = spendLimit(test.max_cost, test.currency);
  return (
    <div className="test">
      <div className="test-head">
        <span className="label">The one test</span>
        <span className="label">Aims at line {test.aims_at}</span>
      </div>
      <div className="test-body">
        <p className="test-do">
          <span className="label">Do this</span>
          {cut(test.do, PAPER.todo)}
        </p>
        <div className="test-grid">
          <div>
            <span className="label">Spend at most</span>
            <span className="big">{limit.big}</span>
            <span className="small">{limit.small}</span>
          </div>
          <div>
            <span className="label">By</span>
            <span className="big">{shortDay(test.by)}</span>
            <span className="small">
              {test.by.slice(0, 4)} · {daysBetween(report.created_at, test.by)} days after this report
            </span>
          </div>
          <div className="stop">
            <span className="label">Stop if</span>
            <span className="big">{rule.big}</span>
            <span className="small">{rule.small}</span>
          </div>
        </div>
      </div>
      {report.notes.test_note && <p className="test-note">{report.notes.test_note}</p>}
    </div>
  );
}

export function Sheet({ report, tight = false }: { report: Report; tight?: boolean }) {
  const cut: Cut = (text, max) => (tight ? brief(text, max) : text);
  const all = [...report.cards.for, ...report.cards.against, ...report.cards.other];
  const cards: ByNumber = new Map(all.map((card) => [card.n, card]));
  const lookups = report.notes.lookups ?? [];
  const unread = report.notes.unread ?? [];
  // A pasted reply is not asked for a table of options, so an empty one would say nothing.
  const showField = report.mode !== "pasted";
  const others = tight ? report.cards.other.slice(0, OTHERS_ON_PAPER) : report.cards.other;
  const field = report.field;

  return (
    <article className="sheet">
      <p className="label sheet-top">
        <span>Idea Grill report · {fullDate(report.created_at)}</span>
        <span>No score · no prediction</span>
      </p>
      <p className="idea-line">{cut(report.idea, PAPER.idea)}</p>

      <div className="verdict">
        <p className="label">Verdict</p>
        <p className="verdict-text">{report.verdict}.</p>
        <p className="reason">{cut(report.reason ?? "", PAPER.reason)}</p>
      </div>

      <h2>What this report does not know</h2>
      <ul className="plain">
        {report.unknowns.map((unknown) => (
          <li key={unknown}>{cut(unknown, PAPER.unknown)}</li>
        ))}
        {report.notes.limits.map((limit) => (
          <li key={limit}>{limit}</li>
        ))}
      </ul>

      <TestBox report={report} cut={cut} />

      <div className="pair">
        <div>
          <h2>Why this verdict</h2>
          <ul className="checks">
            {report.checklist.map((item) => (
              <li key={item.key} className={item.yes ? "yes" : "no"}>
                <span className="mark" aria-hidden="true">
                  {item.yes ? "✓" : "✕"}
                </span>
                <span>
                  <span className="sr">{item.yes ? "Yes: " : "No: "}</span>
                  {item.text}
                </span>
                <span className="ref">{item.ref}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h2>What must be true</h2>
          <table>
            <thead>
              <tr>
                <th className="label">Line</th>
                <th className="label">For this idea to work</th>
                <th className="label">Where it stands</th>
                <th className="label">Cards</th>
              </tr>
            </thead>
            <tbody>
              {report.assumptions.map((line) => {
                const where = standing(line.standing);
                const bearing = numbers(all.filter((card) => card.line === line.n).map((card) => card.n));
                return (
                  <tr key={line.n}>
                    <td data-label="Line">
                      <span>{line.n}</span>
                    </td>
                    <td data-label="Must be true">
                      <span>{cut(line.text, PAPER.line)}</span>
                    </td>
                    <td data-label="Stands">
                      <span className={`stand ${where.tone}`}>{where.label}</span>
                    </td>
                    <td data-label="Cards" className={bearing ? undefined : "missing"}>
                      <span>{bearing || "none"}</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {lookups.length > 0 ? (
        <>
          <h2>Look it up yourself</h2>
          <p className="aux">Nothing was looked up for this report, because no AI was used. Each line is a web search to run yourself. Read both sides before you spend.</p>
          <ul className="looks">
            {lookups.map((lookup) => (
              <li key={lookup.angle}>
                <Source url={lookup.url}>{lookup.label}</Source>
                <span className="query">{lookup.query}</span>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <>
          {showField && <h2>The field</h2>}
          {!showField ? null : field && field.options.length > 0 ? (
            <table>
              <thead>
                <tr>
                  <th className="label">Option</th>
                  <th className="label">What it does</th>
                  <th className="label">Price</th>
                  <th className="label">Main complaint</th>
                </tr>
              </thead>
              <tbody>
                {field.options.map((option) => (
                  <tr key={option.name}>
                    <td data-label="Option">
                      <span>{cut(option.name, PAPER.name)}</span>
                    </td>
                    <FieldCell label="Does" value={option.does} cards={cards} cut={cut} />
                    <FieldCell label="Price" value={option.price} cards={cards} cut={cut} />
                    <FieldCell label="Complaint" value={option.complaint} cards={cards} cut={cut} />
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="empty">No existing option was found with a source.</p>
          )}
          {field && field.findings.length > 0 && (
            <ul className="plain findings">
              {field.findings.map((finding) => (
                <li key={finding.text}>
                  {cut(finding.text, PAPER.finding)}
                  {finding.cards.map((n) => (
                    <Ref key={n} n={n} cards={cards} />
                  ))}
                </li>
              ))}
            </ul>
          )}

          <h2>Evidence</h2>
          <div className="ev-grid">
            <Evidence side="for" title="For" cards={report.cards.for} cut={cut} />
            <Evidence side="against" title="Against" cards={report.cards.against} cut={cut} />
          </div>
          {report.guesses.length > 0 && (
            <p className="aux">
              <span className="label">Guesses · no source</span>
              {report.guesses.map((guess) => cut(guess, PAPER.guess)).join(" ")}
            </p>
          )}
          {unread.length > 0 && (
            <p className="aux">
              <span className="label">Not checked · the page would not open</span>
              {unread.map((item, i) => (
                <span key={item.url + item.quote}>
                  {i > 0 && " · "}
                  <Source url={item.url}>
                    <Address url={item.url} />
                  </Source>
                </span>
              ))}
            </p>
          )}
          {report.cards.other.length > 0 && (
            <p className="aux">
              <span className="label">Other sources</span>
              {others.map((card, i) => (
                <span key={card.n}>
                  {i > 0 && " · "}
                  {card.n}{" "}
                  <Source url={card.url}>
                    <Address url={card.url} />
                  </Source>
                </span>
              ))}
              {others.length < report.cards.other.length && ` · and ${report.cards.other.length - others.length} more, listed on screen`}
            </p>
          )}
          {report.cards.more > 0 && (
            <p className="aux">
              <span className="label">Not shown</span>
              {report.cards.more} more checked {report.cards.more === 1 ? "card" : "cards"}. Each side shows its strongest four.
            </p>
          )}
        </>
      )}
    </article>
  );
}
