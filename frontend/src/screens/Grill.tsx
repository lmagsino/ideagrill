import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";
import { api, say } from "../api";
import { useGrow } from "../components/grow";
import { TOPICS } from "../format";
import { applyMove, waitingOn } from "../talk";
import type { Report, Turn } from "../types";

type Problem = { message: string; retry: () => void };

export function Grill({ run, of, onResearch }: { run: Report; of: number; onResearch: () => void }) {
  const [turns, setTurns] = useState<Turn[]>(run.turns);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const foot = useRef<HTMLDivElement>(null);
  const asked = useRef(false);
  const waiting = waitingOn(turns);
  useGrow(box, text);

  async function next() {
    setBusy("Thinking of the next question");
    setProblem(null);
    try {
      const move = await api.next(run.id);
      if (move.kind === "research") return onResearch();
      setTurns((now) => [...now, { n: move.n, topic: move.topic, question: move.text, answer: null, push: null, push_answer: null }]);
    } catch (error) {
      setProblem({ message: say(error), retry: () => void recover() });
    } finally {
      setBusy(null);
    }
  }

  async function send(answer: string) {
    setBusy("Reading your answer");
    setProblem(null);
    try {
      const move = await api.answer(run.id, answer);
      setTurns((now) => applyMove(now, answer, move));
      setText("");
      if (move.kind === "research") onResearch();
    } catch (error) {
      setProblem({ message: say(error), retry: () => void recover(answer) });
    } finally {
      setBusy(null);
    }
  }

  // After a failed call the server may or may not have kept the answer. Ask it which, then resend or carry on.
  async function recover(answer?: string) {
    setBusy("Trying again");
    setProblem(null);
    try {
      const fresh = await api.run(run.id);
      if (fresh.status !== "grill") return onResearch();
      setTurns(fresh.turns);
      if (!waitingOn(fresh.turns)) await next();
      else if (answer) await send(answer);
      else setBusy(null);
    } catch (error) {
      setProblem({ message: say(error), retry: () => void recover(answer) });
      setBusy(null);
    }
  }

  // A run can be opened with no question waiting: its last AI call failed. Ask for the next one once.
  useEffect(() => {
    if (!asked.current && !waitingOn(run.turns)) {
      asked.current = true;
      void next();
    }
    // Only on first show: later moves are driven by the person's answers.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (busy) return;
    foot.current?.scrollIntoView({ block: "nearest" });
    box.current?.focus({ preventScroll: true });
  }, [busy, turns.length, waiting?.part]);

  function submit(event?: FormEvent) {
    event?.preventDefault();
    const answer = text.trim();
    if (answer && !busy && !problem) void send(answer);
  }

  function keys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) submit(event);
  }

  return (
    <section className="wrap narrow grill">
      <div className="sec-head">
        <h1 className="label">The grill</h1>
        <span className="label">Up to {of} questions</span>
      </div>
      <p className="idea-recap">{run.idea}</p>

      <div aria-live="polite">
        {turns.map((turn) => (
          <div key={turn.n} className="rise">
            <p className="label q-count">
              {turn.n} of {of} · {TOPICS[turn.topic] ?? turn.topic}
            </p>
            <p className="q">{turn.question}</p>
            {turn.answer !== null && (
              <div className="a">
                <span className="label">You</span>
                {turn.answer}
              </div>
            )}
            {turn.push !== null && (
              <div className="push rise">
                <span className="label">One push</span>
                <p className="q">{turn.push}</p>
              </div>
            )}
            {turn.push_answer !== null && (
              <div className="a">
                <span className="label">You</span>
                {turn.push_answer}
              </div>
            )}
          </div>
        ))}
      </div>

      {busy && (
        <p className="thinking" role="status">
          <span className="pulse" aria-hidden="true" />
          {busy}…
        </p>
      )}
      {problem && (
        <div className="problem" role="alert">
          <p>{problem.message}</p>
          <button className="btn ghost" type="button" onClick={problem.retry}>
            Try again
          </button>
        </div>
      )}

      {waiting && (
        <form className="prompt reply" onSubmit={submit}>
          <label className="sr" htmlFor="answer">
            Your answer
          </label>
          <textarea
            id="answer"
            ref={box}
            value={text}
            maxLength={1000}
            disabled={busy !== null || problem !== null}
            placeholder={waiting.part === "push" ? "A job, a place or a number" : "Your answer"}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={keys}
          />
          <div className="reply-row">
            <span className="hint">Enter sends. Shift and Enter makes a new line. “I don't know” is a fine answer.</span>
            <button className="btn" type="submit" disabled={busy !== null || problem !== null || !text.trim()}>
              Send
            </button>
          </div>
        </form>
      )}
      <div ref={foot} />
    </section>
  );
}
