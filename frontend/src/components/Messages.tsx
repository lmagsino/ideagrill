import { type ReactNode, useEffect, useState } from "react";

export function Mark() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
        <path d="M4.5 16.5 14.5 4.5" />
        <path d="M9 19.5 19.5 7" />
        <path d="M14 21.5 21.5 12.5" />
      </g>
    </svg>
  );
}

const CHARS_PER_TICK = 3;
const TICK_MS = 14;

/** How long a text takes to write itself out. */
export function typingMs(text: string): number {
  return Math.ceil(text.length / CHARS_PER_TICK) * TICK_MS;
}

/**
 * Text that writes itself out the first time it is shown. With motion turned off it is simply there.
 * The thread announces new messages to screen readers itself, so this is only what the eye sees.
 */
export function Typed({ text, live, wait = 0 }: { text: string; live: boolean; wait?: number }) {
  const still = !live || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const [shown, setShown] = useState(still ? text.length : 0);

  useEffect(() => {
    if (still) return setShown(text.length);
    setShown(0);
    let timer = 0;
    const begin = window.setTimeout(() => {
      timer = window.setInterval(() => {
        setShown((now) => {
          if (now >= text.length) window.clearInterval(timer);
          return Math.min(text.length, now + CHARS_PER_TICK);
        });
      }, TICK_MS);
    }, wait);
    return () => {
      window.clearTimeout(begin);
      window.clearInterval(timer);
    };
  }, [text, still, wait]);

  return <>{text.slice(0, shown)}</>;
}

/** A message from the app. No bubble: it reads like a page, with a small mark beside it. */
export function Bot({ label, tone, children }: { label?: string; tone?: "push" | "aside"; children: ReactNode }) {
  return (
    <div className={tone ? `msg bot rise ${tone}` : "msg bot rise"}>
      <span className="avatar" aria-hidden="true">
        <Mark />
      </span>
      <div className="msg-body">
        {label && <p className="label">{label}</p>}
        {children}
      </div>
    </div>
  );
}

/** A message from the person. */
export function You({ meta, children }: { meta?: string; children: ReactNode }) {
  return (
    <div className="msg you rise">
      <div className="bubble">
        <span className="sr">You: </span>
        {children}
      </div>
      {meta && <p className="meta">{meta}</p>}
    </div>
  );
}
