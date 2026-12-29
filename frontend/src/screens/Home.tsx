import { type ChangeEvent, type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";
import { api, ApiError, say } from "../api";
import { useGrow } from "../components/grow";
import type { ExampleSummary, Status } from "../types";

const KEPT = "ig-profile";
type Kept = { budget?: string; currency?: string; hours?: string; skills?: string };

// Budget, hours and skills are remembered on this device. The idea itself is not.
function kept(): Kept {
  try {
    const found: unknown = JSON.parse(localStorage.getItem(KEPT) ?? "{}");
    return found && typeof found === "object" ? (found as Kept) : {};
  } catch {
    return {};
  }
}

function amount(text: string): number {
  return text.trim() === "" ? Number.NaN : Number(text.replace(/,/g, ""));
}

export function Home({ status }: { status: Status | null }) {
  const [before] = useState(kept);
  const [idea, setIdea] = useState("");
  const [budget, setBudget] = useState(before.budget ?? "");
  const [currency, setCurrency] = useState(before.currency ?? "PHP");
  const [hours, setHours] = useState(before.hours ?? "");
  const [skills, setSkills] = useState(before.skills ?? "");
  const [examples, setExamples] = useState<ExampleSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  useGrow(box, idea);

  useEffect(() => {
    let current = true;
    api.examples().then(
      (list) => current && setExamples(list),
      () => undefined,
    );
    return () => {
      current = false;
    };
  }, []);

  const blocked = status?.block ?? null;
  const off = busy || !status || blocked !== null;

  function check(): string | null {
    if (idea.trim().length < 3) return "Type your idea first. One or two sentences is enough.";
    const money = amount(budget);
    if (Number.isNaN(money) || money < 0) return "Type a budget as a number. Zero is fine.";
    const time = amount(hours);
    if (Number.isNaN(time) || time <= 0 || time > 168) return "Type how many hours a week you have, from 1 to 168.";
    return null;
  }

  async function submit(event?: FormEvent) {
    event?.preventDefault();
    if (off) return;
    const wrong = check();
    if (wrong) return setProblem(wrong);
    setBusy(true);
    setProblem(null);
    try {
      localStorage.setItem(KEPT, JSON.stringify({ budget, currency, hours, skills }));
    } catch {
      // Nothing is lost if the device will not remember them.
    }
    try {
      const move = await api.start({ idea, budget: amount(budget), currency, hours: amount(hours), skills });
      window.location.hash = `#/run/${encodeURIComponent(move.run)}`;
    } catch (error) {
      // The run exists even when its first question failed, so it can carry on from its own page.
      if (error instanceof ApiError && error.run) window.location.hash = `#/run/${encodeURIComponent(error.run)}`;
      else setProblem(say(error));
      setBusy(false);
    }
  }

  // Typing again clears the last message, so an old complaint never sits next to a corrected field.
  function typed(set: (value: string) => void) {
    return (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
      set(event.target.value);
      setProblem(null);
    };
  }

  function keys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) void submit();
  }

  return (
    <>
      <section className="wrap narrow hero">
        <p className="label">The idea</p>
        <h1>What's your idea?</h1>
        <p className="lede">
          Say it the way you would tell a friend. You get hard questions, both sides from the web, and one small test to run.
        </p>

        <form className="prompt" onSubmit={submit} noValidate>
          <label className="sr" htmlFor="idea">
            Your idea
          </label>
          <textarea
            id="idea"
            ref={box}
            value={idea}
            maxLength={2000}
            disabled={off && !busy}
            placeholder="A project or a product, in a sentence or two"
            onChange={typed(setIdea)}
            onKeyDown={keys}
          />
          <div className="prompt-row">
            <div className="field">
              <label className="label" htmlFor="budget">
                Budget
              </label>
              <span className="money">
                <select aria-label="Currency" value={currency} disabled={off} onChange={typed(setCurrency)}>
                  {(status?.currencies ?? [currency]).map((code) => (
                    <option key={code}>{code}</option>
                  ))}
                </select>
                <input id="budget" inputMode="decimal" autoComplete="off" placeholder="5,000" value={budget} disabled={off} onChange={typed(setBudget)} />
              </span>
            </div>
            <div className="field">
              <label className="label" htmlFor="hours">
                Hours a week
              </label>
              <input id="hours" inputMode="decimal" autoComplete="off" placeholder="6" value={hours} disabled={off} onChange={typed(setHours)} />
            </div>
            <div className="field">
              <label className="label" htmlFor="skills">
                Skills
              </label>
              <input id="skills" autoComplete="off" maxLength={300} placeholder="coding, writing" value={skills} disabled={off} onChange={typed(setSkills)} />
            </div>
            <div className="go">
              <button className="btn" type="submit" disabled={off}>
                {busy ? "Starting" : "Grill it"} <span aria-hidden="true">→</span>
              </button>
            </div>
          </div>
        </form>

        {problem && (
          <p className="problem" role="alert">
            {problem}
          </p>
        )}
        {blocked && status?.mode !== "demo" && (
          <p className="problem" role="status">
            {blocked}
          </p>
        )}
        <p className="fine">No score. No promises. Your idea goes to an AI service and becomes web searches, so leave out secrets.</p>
      </section>

      {examples.length > 0 && (
        <section className="wrap narrow examples">
          <div className="sec-head">
            <h2 className="label">Saved examples</h2>
            <span className="label">Built by hand from real pages</span>
          </div>
          <ul>
            {examples.map((example) => (
              <li key={example.slug}>
                <a href={`#/example/${encodeURIComponent(example.slug)}`}>
                  <span className="title">{example.title}</span>
                  <span className="says">{example.verdict}</span>
                  <span className="arrow" aria-hidden="true">
                    →
                  </span>
                  <span className="idea">{example.idea}</span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}
