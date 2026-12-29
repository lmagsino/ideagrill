import { Fragment, type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { api, say, streams } from "../api";
import { Composer } from "../components/Composer";
import { Final } from "../components/Final";
import { useFollow } from "../components/follow";
import { Bot, Typed, typingMs, You } from "../components/Messages";
import { Work } from "../components/Work";
import { TOPICS } from "../format";
import { applyMove, waitingOn } from "../talk";
import type { Example, Report, Status, Turn } from "../types";

function Opening({ problem }: { problem: string | null }) {
  return (
    <div className="col thread">
      {problem ? (
        <div className="problem" role="alert">
          <p>{problem}</p>
          <a className="btn ghost" href="#/">
            Back to the start
          </a>
        </div>
      ) : (
        <p className="thinking" role="status">
          <span className="pulse" aria-hidden="true" />
          Opening…
        </p>
      )}
    </div>
  );
}

const PAUSE_MS = 180;

/** The questions, the answers, the pushes and the comments, as messages. `fresh` names the ones that just arrived. */
function Turns({ turns, of, fresh }: { turns: Turn[]; of: number; fresh: ReadonlySet<string> }) {
  return (
    <>
      {turns.map((turn, at) => {
        // A comment on the last answer arrives together with this question. The comment writes itself out first.
        const before = turns[at - 1];
        const wait = before?.comment && fresh.has(`c${before.n}`) ? typingMs(before.comment) + PAUSE_MS : 0;
        return (
          <Fragment key={turn.n}>
            <Bot label={`Question ${turn.n} of ${of} · ${TOPICS[turn.topic] ?? turn.topic}`}>
              <p className="q">
                <Typed text={turn.question} live={fresh.has(`q${turn.n}`)} wait={wait} />
              </p>
            </Bot>
            {turn.answer !== null && <You>{turn.answer}</You>}
            {turn.push !== null && (
              <Bot label="One push" tone="push">
                <p className="q">
                  <Typed text={turn.push} live={fresh.has(`p${turn.n}`)} />
                </p>
              </Bot>
            )}
            {turn.push_answer !== null && <You>{turn.push_answer}</You>}
            {turn.comment && (
              <Bot label="Comment" tone="aside">
                <p>
                  <Typed text={turn.comment} live={fresh.has(`c${turn.n}`)} />
                </p>
              </Bot>
            )}
          </Fragment>
        );
      })}
    </>
  );
}

/** The idea as it was typed, then one line on how the talk will go. */
function Idea({ report }: { report: Report }) {
  return (
    <>
      <You>{report.idea}</You>
      <Bot tone="aside">
        <p>Got it. A few questions, one at a time. Short and honest works best.</p>
      </Bot>
    </>
  );
}

/** The verdict message. When it first shows, the page moves to its top line and stops following the thread. */
function Last({ show, follow, children }: { show: boolean; follow: { current: boolean }; children: ReactNode }) {
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!show) return;
    follow.current = false;
    top.current?.scrollIntoView({ block: "start" });
  }, [show, follow]);
  return show ? (
    <div className="final" ref={top}>
      {children}
    </div>
  ) : null;
}

type Problem = { message: string; retry: () => void };

export function RunChat({ id, status, onChange }: { id: string; status: Status | null; onChange: () => void }) {
  const [run, setRun] = useState<Report | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [missing, setMissing] = useState<string | null>(null);
  const [settled, setSettled] = useState(false);
  const [said, setSaid] = useState("");
  const [round, setRound] = useState(0);
  const fresh = useRef(new Set<string>());
  const thread = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const follow = useFollow(thread, run ? id : null);
  const source = useMemo(() => streams.run(id), [id]);
  const of = status?.limits.questions ?? 5;
  const here = `#/run/${encodeURIComponent(id)}`;

  function toResearch() {
    setRun((now) => (now && now.status === "grill" ? { ...now, status: "research" } : now));
    onChange();
  }

  async function next() {
    setBusy("Thinking of the next question");
    setProblem(null);
    try {
      const move = await api.next(id);
      if (move.kind === "research") return toResearch();
      fresh.current.add(`q${move.n}`);
      setSaid(move.text);
      setTurns((now) => [...now, { n: move.n, topic: move.topic, question: move.text, answer: null, push: null, push_answer: null }]);
    } catch (error) {
      setProblem({ message: say(error), retry: () => void recover() });
    } finally {
      setBusy(null);
    }
  }

  async function send(answer: string, about: number) {
    setBusy("Reading your answer");
    setProblem(null);
    try {
      const move = await api.answer(id, answer);
      if (move.kind === "push") fresh.current.add(`p${about}`);
      else if (move.comment) fresh.current.add(`c${about}`);
      if (move.kind === "ask") fresh.current.add(`q${move.n}`);
      setSaid([move.kind !== "push" ? move.comment : null, move.kind !== "research" ? move.text : null].filter(Boolean).join(" "));
      setTurns((now) => applyMove(now, answer, move));
      setText("");
      if (move.kind === "research") toResearch();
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
      const now = await api.run(id);
      setRun(now);
      setTurns(now.turns);
      if (now.status !== "grill") return setBusy(null);
      const waiting = waitingOn(now.turns);
      if (!waiting) await next();
      else if (answer) await send(answer, waiting.n);
      else setBusy(null);
    } catch (error) {
      setProblem({ message: say(error), retry: () => void recover(answer) });
      setBusy(null);
    }
  }

  useEffect(() => {
    let current = true;
    setRun(null);
    setTurns([]);
    setText("");
    setBusy(null);
    setProblem(null);
    setMissing(null);
    setSettled(false);
    setSaid("");
    fresh.current = new Set();
    api.run(id).then(
      (found) => {
        if (!current) return;
        setRun(found);
        setTurns(found.turns);
        // A run can be opened with no question waiting: its last AI call failed. Ask for the next one.
        if (found.status === "grill" && !waitingOn(found.turns)) void next();
      },
      (error) => current && setMissing(say(error)),
    );
    return () => {
      current = false;
    };
    // Only when another run is opened: later moves are driven by the person's answers.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const grilling = run?.status === "grill";
  const waiting = grilling ? waitingOn(turns) : null;

  useEffect(() => {
    if (!busy && waiting) box.current?.focus({ preventScroll: true });
  }, [busy, waiting?.n, waiting?.part]);

  if (!run) return <Opening problem={missing} />;

  function ended() {
    setSettled(true);
    // The finished report, or the reason it stopped, is on the server by now.
    api.run(id).then(setRun, () => undefined);
    onChange();
  }

  // A pasted reply throws the old research away on the server. Follow the new steps from the start.
  function pasted() {
    setSettled(false);
    setRun((now) => (now ? { ...now, status: "research", mode: "pasted", verdict: null } : now));
    setRound((n) => n + 1);
    follow.current = true;
    onChange();
  }

  function submit() {
    const answer = text.trim();
    if (answer && waiting && !busy && !problem) void send(answer, waiting.n);
  }

  const done = run.status === "done" && run.verdict !== null;

  return (
    <>
      <div className="col thread" ref={thread}>
        <Idea report={run} />
        <Turns turns={turns} of={of} fresh={fresh.current} />
        <p className="sr" role="status">
          {said}
        </p>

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

        {!grilling && (
          <Work
            key={round}
            source={source}
            searchLimit={status?.limits.searches ?? 10}
            costLimit={status?.limits.cost_report ?? 0.5}
            spendNote={run.mode === "fake" ? "none · scripted run" : run.mode === "pasted" ? "none · this app called no AI" : null}
            noAi={run.mode === "rules"}
            pasted={run.mode === "pasted"}
            onEnd={ended}
          />
        )}
        <Last show={done && settled} follow={follow}>
          <Final
            report={run}
            reportHref={`${here}/report`}
            again={status?.mode !== "demo"}
            save={(number) => api.result(id, number)}
            paste={status?.mode === "rules" && !status.public && (run.mode === "rules" || run.mode === "pasted") ? { run: id, onPasted: pasted } : undefined}
          />
        </Last>
      </div>

      {waiting && (
        <div className="dock">
          <div className="col">
            <Composer
              id="answer"
              label="Your answer"
              value={text}
              onChange={setText}
              onSend={submit}
              placeholder={waiting.part === "push" ? "A job, a place or a number" : "Your answer"}
              max={1000}
              disabled={busy !== null || problem !== null}
              canSend={text.trim() !== ""}
              box={box}
            >
              <span className="hint">Enter sends. Shift and Enter makes a new line. “I don't know” is a fine answer.</span>
            </Composer>
          </div>
        </div>
      )}
    </>
  );
}

export function ExampleChat({ slug, status }: { slug: string; status: Status | null }) {
  const [example, setExample] = useState<Example | null>(null);
  const [missing, setMissing] = useState<string | null>(null);
  const [ended, setEnded] = useState(false);
  const [skipped, setSkipped] = useState(false);
  const thread = useRef<HTMLDivElement>(null);
  const follow = useFollow(thread, example ? slug : null);
  // Skipping asks for the same steps again with no pauses, so the thread is whole when the verdict shows.
  const source = useMemo(() => (skipped ? streams.exampleAtOnce(slug) : streams.example(slug)), [slug, skipped]);

  useEffect(() => {
    let current = true;
    setExample(null);
    setMissing(null);
    setEnded(false);
    setSkipped(false);
    api.example(slug).then(
      (found) => current && setExample(found),
      (error) => current && setMissing(say(error)),
    );
    return () => {
      current = false;
    };
  }, [slug]);

  if (!example) return <Opening problem={missing} />;
  const report = example.report;

  return (
    <div className="col thread" ref={thread}>
      <p className="inline-note">
        <span className="label">Saved example</span>
        {example.note} This is a replay of how its report was put together.
      </p>
      <Idea report={report} />
      <Turns turns={report.turns} of={status?.limits.questions ?? 5} fresh={new Set()} />
      <Work
        key={skipped ? "at once" : "paced"}
        source={source}
        searchLimit={status?.limits.searches ?? 10}
        costLimit={0}
        spendNote="none · saved example"
        onSkip={skipped ? undefined : () => setSkipped(true)}
        onEnd={() => setEnded(true)}
      />
      <Last show={ended} follow={follow}>
        <Final
          report={report}
          reportHref={`#/example/${encodeURIComponent(slug)}/report`}
          again={status?.mode !== "demo"}
          save={(number) => api.exampleResult(slug, number)}
        />
      </Last>
    </div>
  );
}
