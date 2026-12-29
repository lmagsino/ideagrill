import { useEffect, useId, useState } from "react";
import { api, say } from "../api";

type Props = {
  run: string;
  /** True once a reply has been pasted for this report. */
  again: boolean;
  onPasted: () => void;
};

/** Evidence with no AI set up: the person carries a prompt to an AI chat they already use, and brings its reply back. */
export function Paste({ run, again, onPasted }: Props) {
  const [prompt, setPrompt] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState("");
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const field = useId();

  async function load(): Promise<string | null> {
    if (prompt !== null) return prompt;
    try {
      const made = (await api.prompt(run)).prompt;
      setPrompt(made);
      return made;
    } catch (error) {
      setProblem(say(error));
      return null;
    }
  }

  // Loaded ahead of the click: some browsers refuse to copy once a click has waited on the network.
  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run]);

  async function copy() {
    setProblem(null);
    const text = await load();
    if (text === null) return;
    try {
      await navigator.clipboard.writeText(text);
      setCopied("Copied. Paste it into your AI chat.");
    } catch {
      // No clipboard access (an older browser, or the page lost focus): show the prompt to copy by hand.
      setOpen(true);
      setCopied("Could not copy it for you. Select the prompt below and copy it.");
    }
  }

  async function send() {
    const text = reply.trim();
    if (!text || busy) return;
    setBusy(true);
    setProblem(null);
    try {
      await api.reply(run, text);
      setReply("");
      onPasted();
    } catch (error) {
      setProblem(say(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="paste" aria-labelledby={`${field}-title`}>
      <h3 className="sub" id={`${field}-title`}>
        {again ? "Paste another reply" : "Get evidence from an AI chat you already use"}
      </h3>
      <p className="small">
        {again
          ? "A new reply rebuilds this report from the start. Your answers stay."
          : "No AI is set up in this app, so nothing was looked up. An AI chat that can search the web, such as ChatGPT, Claude or Gemini, can do the looking. This app then checks what it says."}
      </p>
      <ol>
        <li>
          <button className="btn ghost" type="button" onClick={() => void copy()}>
            Copy the prompt
          </button>
          <span className="small" role="status">
            {copied}
          </span>
          <details
            open={open}
            onToggle={(event) => {
              setOpen(event.currentTarget.open);
              if (event.currentTarget.open) void load();
            }}
          >
            <summary className="label">Read the prompt</summary>
            <pre tabIndex={0}>{prompt ?? "Loading…"}</pre>
          </details>
        </li>
        <li>Paste it into the AI chat and wait for its reply.</li>
        <li>
          <label htmlFor={field}>Paste its whole reply here</label>
          <textarea id={field} rows={5} value={reply} onChange={(event) => setReply(event.target.value)} disabled={busy} spellCheck={false} />
          <button className="btn" type="button" onClick={() => void send()} disabled={busy || reply.trim() === ""}>
            {busy ? "Reading the reply…" : "Check the reply"}
          </button>
        </li>
      </ol>
      {problem && (
        <p className="problem" role="alert">
          {problem}
        </p>
      )}
      <p className="small">
        This app opens each page the reply names, from this computer, and keeps a quote only when it finds those words on the page. Everything else is listed
        as a guess. It cannot tell whether a quote proves its claim, so read each card.
      </p>
    </section>
  );
}
