import { useEffect, useRef, useState } from "react";
import { api, ApiError, say } from "../api";
import { Composer } from "../components/Composer";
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

const LEDE: Record<string, string> = {
  rules: "Say it the way you would tell a friend. You get five hard questions, a plain comment on each answer, and one small test to run.",
  demo: "This copy only shows the saved examples. Open one from the list to see how a grill goes.",
};
const LEDE_AI = "Say it the way you would tell a friend. You get hard questions, both sides from the web, and one small test to run.";

const FINE: Record<string, string> = {
  rules: "No AI is used. Nothing leaves this computer unless you open one of the search links at the end.",
  fake: "Scripted test run. Nothing is sent anywhere and nothing is researched.",
  demo: "",
};
const FINE_AI = "Your idea goes to an AI service and becomes web searches, so leave out secrets.";

export function NewChat({ status, examples }: { status: Status | null; examples: ExampleSummary[] }) {
  const [before] = useState(kept);
  const [idea, setIdea] = useState("");
  const [budget, setBudget] = useState(before.budget ?? "");
  const [currency, setCurrency] = useState(before.currency ?? "PHP");
  const [hours, setHours] = useState(before.hours ?? "");
  const [skills, setSkills] = useState(before.skills ?? "");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  const budgetBox = useRef<HTMLInputElement>(null);
  const hoursBox = useRef<HTMLInputElement>(null);

  const blocked = status?.block ?? null;
  const off = busy || !status || blocked !== null;
  const mode = status?.mode ?? "";

  useEffect(() => {
    if (status && !blocked) box.current?.focus({ preventScroll: true });
  }, [status, blocked]);

  // Each message says what is wrong and puts the cursor where it can be fixed.
  function check(): string | null {
    if (idea.trim().length < 3) {
      box.current?.focus();
      return "Type your idea first. One or two sentences is enough.";
    }
    const money = amount(budget);
    if (Number.isNaN(money) || money < 0) {
      budgetBox.current?.focus();
      return "Type a budget as a number. Zero is fine.";
    }
    const time = amount(hours);
    if (Number.isNaN(time) || time <= 0 || time > 168) {
      hoursBox.current?.focus();
      return "Type how many hours a week you have, from 1 to 168.";
    }
    return null;
  }

  async function submit() {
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
    return (value: string) => {
      set(value);
      setProblem(null);
    };
  }

  return (
    <div className="col fresh">
      <h1>What's your idea?</h1>
      <p className="lede">{LEDE[mode] ?? LEDE_AI}</p>

      <Composer
        id="idea"
        label="Your idea"
        value={idea}
        onChange={typed(setIdea)}
        onSend={() => void submit()}
        placeholder="A project or a product, in a sentence or two"
        max={2000}
        disabled={off}
        sendLabel={busy ? "Starting" : "Grill it"}
        box={box}
      >
        <div className="fields">
          <div className="field">
            <label className="label" htmlFor="budget">
              Budget
            </label>
            <span className="money">
              <select aria-label="Currency" value={currency} disabled={off} onChange={(event) => typed(setCurrency)(event.target.value)}>
                {(status?.currencies ?? [currency]).map((code) => (
                  <option key={code}>{code}</option>
                ))}
              </select>
              <input id="budget" ref={budgetBox} inputMode="decimal" autoComplete="off" placeholder="5,000" value={budget} disabled={off} onChange={(event) => typed(setBudget)(event.target.value)} />
            </span>
          </div>
          <div className="field">
            <label className="label" htmlFor="hours">
              Hours a week
            </label>
            <input id="hours" ref={hoursBox} inputMode="decimal" autoComplete="off" placeholder="6" value={hours} disabled={off} onChange={(event) => typed(setHours)(event.target.value)} />
          </div>
          <div className="field">
            <label className="label" htmlFor="skills">
              Skills
            </label>
            <input id="skills" autoComplete="off" maxLength={300} placeholder="coding, writing" value={skills} disabled={off} onChange={(event) => typed(setSkills)(event.target.value)} />
          </div>
        </div>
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
        No score. No promises. {FINE[mode] ?? FINE_AI}
      </p>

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
