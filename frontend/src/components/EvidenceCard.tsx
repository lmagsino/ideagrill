import { safeUrl } from "../format";
import type { Card } from "../types";

export function EvidenceCard({ card }: { card: Card }) {
  const url = safeUrl(card.url);
  return (
    <article className="card">
      <div className="card-top">
        <span className="num">
          <span className="sr">Card </span>
          {card.n}
        </span>
        <span className="tag">{card.tag}</span>
        {card.line !== null && <span className="label bears">Line {card.line}</span>}
      </div>
      <h3>{card.claim}</h3>
      <blockquote>“{card.quote}”</blockquote>
      <div className="card-foot">
        {url ? (
          <a href={url} target="_blank" rel="noopener noreferrer">
            {card.domain} ↗<span className="sr"> (opens in a new tab)</span>
          </a>
        ) : (
          <span>{card.domain}</span>
        )}
        <span>{card.page_age ? `${card.page_age} · ` : ""}quote checked</span>
      </div>
    </article>
  );
}
