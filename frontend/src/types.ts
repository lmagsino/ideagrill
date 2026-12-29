export type Mode = "demo" | "live" | "fake" | "rules" | "pasted" | "example";

export type Status = {
  mode: Exclude<Mode, "example">;
  model: string | null;
  limits: { questions: number; searches: number; cost_report: number; cost_day: number; cost_total: number };
  spent: { today: number; total: number };
  block: string | null;
  currencies: string[];
  /** True on the public copy: no AI, nothing kept on the server, and the person's ideas stay in their browser. */
  public: boolean;
};

export type Profile = { budget: number; currency: string; hours: number; skills: string };

export type Turn = {
  n: number;
  topic: string;
  question: string;
  answer: string | null;
  push: string | null;
  push_answer: string | null;
  /** One plain line on the final answer. Only the no-AI rules write these. */
  comment?: string | null;
};

export type Move =
  | { run: string; kind: "ask" | "push"; n: number; of: number; topic: string; text: string; comment?: string }
  | { run: string; kind: "research"; comment?: string };

/** A web search the person can run themselves. It is a search page, not a source. */
export type Lookup = { angle: string; label: string; query: string; url: string };

export type Side = "for" | "against" | "context";

export type Card = {
  n: number;
  side: Side;
  tag: "said" | "did" | "paid";
  line: number | null;
  claim: string;
  quote: string;
  url: string;
  domain: string;
  title: string;
  page_age: string | null;
};

export type Cell = { text: string; card: number | null };

export type TestPlan = {
  do: string;
  max_cost: number;
  currency: string;
  by: string;
  measure: string;
  stop_below: number;
  out_of: number | null;
  aims_at: number;
  aims_at_text: string;
};

export type Outcome = "Stop" | "Continue";

export type Report = {
  id: string;
  created_at: string;
  mode: Mode;
  status: "grill" | "ready" | "research" | "done" | "failed";
  idea: string;
  profile: Profile;
  turns: Turn[];
  brief: { facts: string[]; person: string; must_be_true: string[] } | null;
  verdict: string | null;
  reason: string | null;
  unknowns: string[];
  checklist: { key: string; text: string; yes: boolean; ref: string; cards: number[] }[];
  assumptions: { n: number; text: string; standing: string | null }[];
  field: { options: { name: string; does: Cell; price: Cell; complaint: Cell }[]; findings: { text: string; cards: number[] }[] } | null;
  cards: { for: Card[]; against: Card[]; other: Card[]; more: number };
  guesses: string[];
  test: TestPlan | null;
  result: { number: number | null; outcome: Outcome | null };
  notes: { limits: string[]; test_note: string | null; lookups?: Lookup[]; unread?: Unread[] };
  totals: { ms: number; input_tokens: number; output_tokens: number; searches: number; cost: number };
};

export type Example = { slug: string; title: string; built: string; note: string; report: Report };
export type ExampleSummary = { slug: string; title: string; idea: string; verdict: string; note: string };
export type PastRun = {
  id: string;
  created_at: string;
  mode: Mode;
  status: Report["status"];
  idea: string;
  verdict: string | null;
  result_outcome: Outcome | null;
};

export type StepEvent = {
  n: number;
  kind: string;
  label: string;
  data: Record<string, unknown> | null;
  totals: { searches: number; cost: number };
};

/** A claim from a pasted reply whose page would not open, so its quote was never checked. */
export type Unread = { claim: string; quote: string; url: string };
