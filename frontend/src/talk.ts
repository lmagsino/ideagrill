import type { Move, Turn } from "./types";

/** The question that still needs an answer, and whether it is the first answer or the answer to a push. */
export function waitingOn(turns: Turn[]): { n: number; part: "answer" | "push" } | null {
  const last = turns[turns.length - 1];
  if (!last) return null;
  if (last.answer === null) return { n: last.n, part: "answer" };
  if (last.push !== null && last.push_answer === null) return { n: last.n, part: "push" };
  return null;
}

/** The conversation after the server accepted `text` and replied with `move`. */
export function applyMove(turns: Turn[], text: string, move: Move): Turn[] {
  const waiting = waitingOn(turns);
  const next = turns.map((turn) => {
    if (!waiting || turn.n !== waiting.n) return turn;
    // The comment is about the final answer, so a push never carries one.
    const said = move.kind !== "push" && move.comment ? { comment: move.comment } : {};
    if (waiting.part === "push") return { ...turn, push_answer: text, ...said };
    return move.kind === "push" ? { ...turn, answer: text, push: move.text } : { ...turn, answer: text, ...said };
  });
  if (move.kind === "ask") {
    next.push({ n: move.n, topic: move.topic, question: move.text, answer: null, push: null, push_answer: null });
  }
  return next;
}
