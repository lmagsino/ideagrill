import { ApiError } from "./errors";
import { type Holder, keptRuns, type Played } from "./kept";
import type { Example, ExampleSummary, Move, Outcome, PastRun, Report, Status, StepEvent } from "./types";

export { ApiError };

const OWN_NAMES = ["127.0.0.1", "localhost", "[::1]", "::1"];

/** True when the page comes from the app running on this computer, and not from the public copy on the web. */
export function onThisComputer(): boolean {
  return typeof window === "undefined" || OWN_NAMES.includes(window.location.hostname);
}

const offline = () =>
  onThisComputer() ? "The app's server did not answer. Check that it is running, then try again." : "The site did not answer. Check your connection, then try again.";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(
      path,
      body === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
    );
  } catch {
    throw new ApiError(offline(), 0);
  }
  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    // A reply with no JSON is handled below as a failed call.
  }
  if (!response.ok || data === null) {
    const said = data as { message?: unknown; run?: unknown } | null;
    throw new ApiError(
      typeof said?.message === "string" ? said.message : offline(),
      response.status,
      typeof said?.run === "string" ? said.run : undefined,
    );
  }
  return data as T;
}

export function say(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong on this page. Reload it and try again.";
}

const id = encodeURIComponent;

/** The person's runs where the app runs on their own computer: its server keeps them. */
const onServer = {
  start: (body: { idea: string }) => call<Move>("/api/runs", body),
  next: (run: string) => call<Move>(`/api/runs/${id(run)}/next`, {}),
  answer: (run: string, text: string) => call<Move>(`/api/runs/${id(run)}/answer`, { text }),
  run: (run: string) => call<Report>(`/api/runs/${id(run)}`),
  result: (run: string, number: number) => call<{ number: number; outcome: Outcome }>(`/api/runs/${id(run)}/result`, { number }),
  runs: () => call<PastRun[]>("/api/runs"),
};

function browserStore(): Holder | null {
  try {
    return window.localStorage;
  } catch {
    // No window in a test, or a browser that refuses storage.
    return null;
  }
}

function newId(): string {
  return Array.from(crypto.getRandomValues(new Uint8Array(6)), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

let kept: ReturnType<typeof keptRuns> | null = null;
/** The person's runs on the public copy: this browser keeps them, and the server only plays what it is sent. */
const inBrowser = () => (kept ??= keptRuns(browserStore(), (idea, answers) => call<Played>("/api/play", { idea, answers }), newId));

let isPublic: Promise<boolean> | null = null;

function status(): Promise<Status> {
  const asked = call<Status>("/api/status");
  const answer = asked.then((now) => now.public === true);
  isPublic = answer;
  // A failed ask is forgotten, so the next call about a run asks again.
  answer.catch(() => {
    if (isPublic === answer) isPublic = null;
  });
  return asked;
}

/** A screen can ask for a run before the page has heard which copy it is on, so every call about a run waits for that. */
async function runs(): Promise<typeof onServer> {
  if (!isPublic) status().catch(() => undefined);
  return (await isPublic!) ? inBrowser() : onServer;
}

export const api = {
  status,
  start: (body: { idea: string }) => runs().then((mine) => mine.start(body)),
  next: (run: string) => runs().then((mine) => mine.next(run)),
  answer: (run: string, text: string) => runs().then((mine) => mine.answer(run, text)),
  run: (run: string) => runs().then((mine) => mine.run(run)),
  result: (run: string, number: number) => runs().then((mine) => mine.result(run, number)),
  runs: () => runs().then((mine) => mine.runs()),
  /** Remove every idea the public copy kept in this browser. */
  forget: () => inBrowser().clear(),
  /** False when this browser stores nothing, so the public copy's list is gone when the page is closed. */
  lasting: () => inBrowser().lasting(),
  prompt: (run: string) => call<{ prompt: string }>(`/api/runs/${id(run)}/prompt`),
  reply: (run: string, reply: string) => call<{ kind: string; run: string }>(`/api/runs/${id(run)}/reply`, { reply }),
  examples: () => call<ExampleSummary[]>("/api/examples"),
  example: (slug: string) => call<Example>(`/api/examples/${id(slug)}`),
  exampleResult: (slug: string, number: number) =>
    call<{ number: number; outcome: Outcome }>(`/api/examples/${id(slug)}/result`, { number }),
};

/** Where a run's steps come from. */
export type Source = {
  url: (after: number) => string;
  /** Set for one of the person's own runs. On the public copy its steps are already in this browser. */
  run?: string;
};

export const streams = {
  run: (run: string): Source => ({ run, url: (after) => `/api/runs/${id(run)}/stream?after=${after}` }),
  // A saved example replays with pauses. After a dropped connection it catches up at once instead.
  example: (slug: string): Source => ({ url: (after) => `/api/examples/${id(slug)}/stream${after ? "?fast=1" : ""}` }),
  exampleAtOnce: (slug: string): Source => ({ url: () => `/api/examples/${id(slug)}/stream?fast=1` }),
};

type Watcher = { step(step: StepEvent): void; end(status: string): void; lost(): void };

/** Follow a run's steps. Returns a function that stops following. */
export function watch(source: Source, on: Watcher, retries = 3): () => void {
  const run = source.run;
  if (run === undefined) return follow(source.url, on, retries);

  let stop = () => undefined as void;
  let stopped = false;
  runs().then(
    (mine) => {
      if (stopped) return;
      if (mine === onServer) return void (stop = follow(source.url, on, retries));
      // The public copy worked out every step before it answered, so there is no stream to wait on.
      const found = inBrowser().steps(run);
      if (!found) return on.lost();
      found.steps.forEach((step) => on.step(step));
      on.end(found.status);
    },
    () => stopped || on.lost(),
  );
  return () => {
    stopped = true;
    stop();
  };
}

function follow(url: (after: number) => string, on: Watcher, retries: number): () => void {
  let source: EventSource | null = null;
  let last = 0;
  let left = retries;
  let closed = false;
  let timer: ReturnType<typeof setTimeout> | undefined;

  const close = () => {
    closed = true;
    source?.close();
    clearTimeout(timer);
  };

  const open = () => {
    source = new EventSource(url(last));
    source.addEventListener("step", (event) => {
      try {
        const step = JSON.parse((event as MessageEvent<string>).data) as StepEvent;
        last = Math.max(last, step.n);
        left = retries;
        on.step(step);
      } catch {
        // One unreadable step is skipped. The stream carries on.
      }
    });
    source.addEventListener("end", (event) => {
      close();
      let status = "unknown";
      try {
        status = (JSON.parse((event as MessageEvent<string>).data) as { status: string }).status;
      } catch {
        // Keep "unknown".
      }
      on.end(status);
    });
    // EventSource reconnects by itself from the start. Reopening by hand lets it ask only for the steps it has not seen.
    source.onerror = () => {
      source?.close();
      if (closed) return;
      if (left-- > 0) timer = setTimeout(open, 1000);
      else on.lost();
    };
  };

  open();
  return close;
}
