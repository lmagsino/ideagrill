import { useEffect, useRef, useState } from "react";
import { api, ApiError, say } from "../api";
import { Composer } from "../components/Composer";
import type { ExampleSummary, Status } from "../types";
import { finePrint, FULL_APP } from "../where";

// Earlier versions kept a budget, hours and skills on this device. Nothing asks for them now, so they are cleared.
const OLD_KEPT = "ig-profile";

const LEDE: Record<string, string> = {
  rules: "Say it the way you would tell a friend. You get five hard questions, a plain comment on each answer, and one small test to run.",
  demo: "This copy only shows the saved examples. Open one from the list to see how a grill goes.",
};
const LEDE_AI = "Say it the way you would tell a friend. You get hard questions, both sides from the web, and one small test to run.";

export function NewChat({ status, examples }: { status: Status | null; examples: ExampleSummary[] }) {
  const [idea, setIdea] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);

  const blocked = status?.block ?? null;
  const off = busy || !status || blocked !== null;
  const mode = status?.mode ?? "";

  useEffect(() => {
    if (status && !blocked) box.current?.focus({ preventScroll: true });
  }, [status, blocked]);

  useEffect(() => {
    try {
      localStorage.removeItem(OLD_KEPT);
    } catch {
      // A device that blocks storage never kept them.
    }
  }, []);

  async function submit() {
    if (off) return;
    if (idea.trim().length < 3) {
      box.current?.focus();
      return setProblem("Type your idea first. One or two sentences is enough.");
    }
    setBusy(true);
    setProblem(null);
    try {
      const move = await api.start({ idea });
      window.location.hash = `#/run/${encodeURIComponent(move.run)}`;
    } catch (error) {
      // The run exists even when its first question failed, so it can carry on from its own page.
      if (error instanceof ApiError && error.run) window.location.hash = `#/run/${encodeURIComponent(error.run)}`;
      else setProblem(say(error));
      setBusy(false);
    }
  }

  // Typing again clears the last message, so an old complaint never sits under a corrected idea.
  function typed(value: string) {
    setIdea(value);
    setProblem(null);
  }

  return (
    <div className="col fresh">
      <h1>What's your idea?</h1>
      <p className="lede">{LEDE[mode] ?? LEDE_AI}</p>

      <Composer
        id="idea"
        label="Your idea"
        value={idea}
        onChange={typed}
        onSend={() => void submit()}
        placeholder="Something you want to make, start or change. A sentence or two is enough."
        max={2000}
        disabled={off}
        sendLabel={busy ? "Starting" : "Grill it"}
        box={box}
      >
        <span className="hint">Enter sends. Shift and Enter makes a new line.</span>
      </Composer>

      {problem && (
        <p className="problem" role="alert">
          {problem}
        </p>
      )}
      {blocked && mode !== "demo" && (
        <p className="problem" role="status">
          {blocked}
        </p>
      )}
      <p className="fine">
        No score. No promises. {finePrint(mode, status?.public === true)}
      </p>
      {status?.public && (
        <p className="fine">
          The full app runs on your own computer. It can also check a reply from an AI chat you already use.{" "}
          <a href={FULL_APP} target="_blank" rel="noopener noreferrer">
            Get it on GitHub
          </a>
        </p>
      )}

      {examples.length > 0 && (
        <div className="starters">
          <h2 className="label">Or open a saved example · built by hand from real pages</h2>
          <ul>
            {examples.map((example) => (
              <li key={example.slug}>
                <a href={`#/example/${encodeURIComponent(example.slug)}`}>
                  <span className="title">{example.title}</span>
                  <span className="says">{example.verdict}</span>
                  <span className="idea">{example.idea}</span>
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
