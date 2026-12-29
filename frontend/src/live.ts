import type { Card, StepEvent } from "./types";

export type RailLine = { n: number; key: string; text: string; tone: "plain" | "search" | "warn" };

export type Live = {
  last: number;
  now: string;
  rail: RailLine[];
  cards: Card[];
  guesses: string[];
  searches: number;
  cost: number;
  verdict: string | null;
  reason: string | null;
  limits: string[];
  blocked: number;
  stopped: string | null;
  ended: "done" | "failed" | null;
  /** True when the run had no AI, so nothing was looked up. */
  manual: boolean;
};

const KEYS: Record<string, string> = {
  brief: "Brief", angle: "Angle", search: "Search", read: "Read", card: "Card", guess: "Guess", check: "Check",
  blocked: "Blocked", limit: "Limit", judge: "Judge", test: "Test", verdict: "Verdict", done: "Done", error: "Stopped",
  spent: "Cost", manual: "No AI", pages: "Pages", unread: "Not opened",
};
// The questions have their own screen. "now" only feeds the line that says what is happening.
const NOT_IN_LOG = new Set(["ask", "review", "skip", "now"]);
const SIDES = new Set(["for", "against", "context"]);

export function start(): Live {
  return { last: 0, now: "", rail: [], cards: [], guesses: [], searches: 0, cost: 0, verdict: null, reason: null, limits: [], blocked: 0, stopped: null, ended: null, manual: false };
}

function asCard(data: StepEvent["data"]): Card | null {
  if (!data || typeof data.n !== "number" || typeof data.claim !== "string" || typeof data.quote !== "string") return null;
  if (typeof data.url !== "string" || !SIDES.has(data.side as string)) return null;
  return data as unknown as Card;
}

export function fold(state: Live, step: StepEvent): Live {
  // A reconnect replays earlier steps. Each step counts once.
  if (step.n <= state.last) return state;
  const next: Live = { ...state, last: step.n, searches: step.totals.searches, cost: step.totals.cost };
  let text = step.label;
  let tone: RailLine["tone"] = "plain";

  switch (step.kind) {
    case "now":
      next.now = step.label;
      break;
    case "search":
      tone = "search";
      break;
    case "card": {
      const card = asCard(step.data);
      if (!card) return next;
      next.cards = [...state.cards, card];
      text = `${card.n} · ${card.side === "context" ? "background" : card.side} · ${card.domain}`;
      break;
    }
    case "guess":
      if (step.label && !state.guesses.includes(step.label)) next.guesses = [...state.guesses, step.label];
      break;
    case "manual":
      next.manual = true;
      tone = "warn";
      break;
    case "unread":
      tone = "warn";
      break;
    case "blocked":
      next.blocked = state.blocked + 1;
      tone = "warn";
      break;
    case "limit":
      next.limits = [...state.limits, step.label];
      tone = "warn";
      break;
    case "verdict":
      next.verdict = step.label;
      next.reason = typeof step.data?.reason === "string" ? step.data.reason : null;
      next.now = "";
      break;
    case "done":
      next.ended = "done";
      next.now = "";
      break;
    case "error":
      next.stopped = step.label;
      next.ended = "failed";
      next.now = "";
      tone = "warn";
      break;
  }

  if (!NOT_IN_LOG.has(step.kind)) {
    next.rail = [...state.rail, { n: step.n, key: KEYS[step.kind] ?? step.kind, text, tone }];
  }
  return next;
}
