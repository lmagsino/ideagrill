import type { Example, ExampleSummary, Move, Outcome, PastRun, Report, Status, StepEvent } from "./types";

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly run?: string) {
    super(message);
  }
}

const OFFLINE = "The app's server did not answer. Check that it is running, then try again.";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(
      path,
      body === undefined ? undefined : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
    );
  } catch {
    throw new ApiError(OFFLINE, 0);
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
      typeof said?.message === "string" ? said.message : OFFLINE,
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

export const api = {
  status: () => call<Status>("/api/status"),
  start: (body: { idea: string }) => call<Move>("/api/runs", body),
  next: (run: string) => call<Move>(`/api/runs/${id(run)}/next`, {}),
  answer: (run: string, text: string) => call<Move>(`/api/runs/${id(run)}/answer`, { text }),
  run: (run: string) => call<Report>(`/api/runs/${id(run)}`),
  result: (run: string, number: number) => call<{ number: number; outcome: Outcome }>(`/api/runs/${id(run)}/result`, { number }),
  runs: () => call<PastRun[]>("/api/runs"),
  prompt: (run: string) => call<{ prompt: string }>(`/api/runs/${id(run)}/prompt`),
  reply: (run: string, reply: string) => call<{ kind: string; run: string }>(`/api/runs/${id(run)}/reply`, { reply }),
  examples: () => call<ExampleSummary[]>("/api/examples"),
  example: (slug: string) => call<Example>(`/api/examples/${id(slug)}`),
  exampleResult: (slug: string, number: number) =>
    call<{ number: number; outcome: Outcome }>(`/api/examples/${id(slug)}/result`, { number }),
};

export const streams = {
  run: (run: string) => (after: number) => `/api/runs/${id(run)}/stream?after=${after}`,
  // A saved example replays with pauses. After a dropped connection it catches up at once instead.
  example: (slug: string) => (after: number) => `/api/examples/${id(slug)}/stream${after ? "?fast=1" : ""}`,
  exampleAtOnce: (slug: string) => () => `/api/examples/${id(slug)}/stream?fast=1`,
};

type Watcher = { step(step: StepEvent): void; end(status: string): void; lost(): void };

/** Follow a run's steps. Returns a function that stops following. */
export function watch(url: (after: number) => string, on: Watcher, retries = 3): () => void {
  let source: EventSource | null = null;
  let last = 0;
  let left = retries;
  let closed = false;
  let timer = 0;

  const close = () => {
    closed = true;
    source?.close();
    window.clearTimeout(timer);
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
      if (left-- > 0) timer = window.setTimeout(open, 1000);
      else on.lost();
    };
  };

  open();
  return close;
}
