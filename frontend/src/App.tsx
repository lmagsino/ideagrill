import { useEffect, useRef, useState } from "react";
import { api, onThisComputer } from "./api";
import { Mark } from "./components/Messages";
import { Side } from "./components/Side";
import { NewChat } from "./screens/NewChat";
import { ExampleReport, RunReport } from "./screens/ReportPage";
import { ExampleChat, RunChat } from "./screens/Thread";
import type { ExampleSummary, PastRun, Status } from "./types";
import { listTitle, noAiNote, notConnected } from "./where";

function parts(hash: string): string[] {
  return hash
    .replace(/^#\/?/, "")
    .split("/")
    .filter(Boolean)
    .map((part) => {
      try {
        return decodeURIComponent(part);
      } catch {
        return part;
      }
    });
}

function useRoute(): string[] {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const changed = () => {
      setHash(window.location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", changed);
    return () => window.removeEventListener("hashchange", changed);
  }, []);
  return parts(hash);
}

const DRAWER = "(max-width: 56rem)";

function useDrawer(): boolean {
  const [drawer, setDrawer] = useState(() => window.matchMedia(DRAWER).matches);
  useEffect(() => {
    const query = window.matchMedia(DRAWER);
    const changed = () => setDrawer(query.matches);
    query.addEventListener("change", changed);
    return () => query.removeEventListener("change", changed);
  }, []);
  return drawer;
}

function Banner({ label, text }: { label: string; text: string }) {
  return (
    <div className="note">
      <p className="col">
        <span className="label">{label}</span>
        {text}
      </p>
    </div>
  );
}

export function App() {
  const route = useRoute();
  const where = route.join("/");
  const drawer = useDrawer();
  const [status, setStatus] = useState<Status | null>(null);
  const [down, setDown] = useState(false);
  const [runs, setRuns] = useState<PastRun[] | null>(null);
  const [examples, setExamples] = useState<ExampleSummary[]>([]);
  const [changes, setChanges] = useState(0);
  const [open, setOpen] = useState(false);
  const [theme, setTheme] = useState(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
  const menuButton = useRef<HTMLButtonElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);

  // Asked again on each move between screens, so the limits and the spend shown are current.
  useEffect(() => {
    let current = true;
    api.status().then(
      (fresh) => current && (setStatus(fresh), setDown(false)),
      () => current && setDown(true),
    );
    return () => {
      current = false;
    };
  }, [where]);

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

  const own = status !== null && status.mode !== "demo";
  useEffect(() => {
    if (!own) return;
    let current = true;
    api.runs().then(
      (list) => current && setRuns(list),
      () => undefined,
    );
    return () => {
      current = false;
    };
  }, [own, where, changes]);

  // The drawer closes on every move, and when the window grows wide enough to show the list beside the page.
  useEffect(() => setOpen(false), [where, drawer]);
  const wasOpen = useRef(false);
  useEffect(() => {
    // Focus moves in with the drawer and back to the button that opened it. Both wait for the draw that lifts "inert".
    if (!open) {
      if (wasOpen.current) menuButton.current?.focus();
      wasOpen.current = false;
      return;
    }
    wasOpen.current = true;
    closeButton.current?.focus();
    document.body.style.overflow = "hidden";
    const keys = (event: KeyboardEvent) => event.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", keys);
    return () => {
      document.body.style.overflow = "";
      window.removeEventListener("keydown", keys);
    };
  }, [open]);
  const shut = () => setOpen(false);

  const isPublic = status?.public === true;
  function forget() {
    if (!window.confirm("Remove every idea kept in this browser? This cannot be undone.")) return;
    api.forget();
    setRuns([]);
    setChanges((n) => n + 1);
    window.location.hash = "#/";
  }

  function switchTheme() {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("ig-theme", next);
    } catch {
      // Private windows can refuse storage. The choice then lasts until the page is closed.
    }
    setTheme(next);
  }

  let screen = <NewChat status={status} examples={examples} />;
  if (route[0] === "run" && route[1]) {
    screen = route[2] === "report" ? <RunReport id={route[1]} status={status} /> : <RunChat id={route[1]} status={status} onChange={() => setChanges((n) => n + 1)} />;
  } else if (route[0] === "example" && route[1]) {
    screen = route[2] === "report" ? <ExampleReport slug={route[1]} /> : <ExampleChat slug={route[1]} status={status} />;
  }

  return (
    <div className="shell">
      <Side here={where} runs={runs} examples={examples} own={own} ownTitle={listTitle(isPublic, !isPublic || api.lasting())} onForget={isPublic ? forget : undefined} theme={theme} onTheme={switchTheme} drawer={drawer} open={open} onClose={shut} closeButton={closeButton} />
      {open && <button className="scrim" type="button" tabIndex={-1} aria-label="Close the list" onClick={shut} />}

      <div className="main" inert={drawer && open}>
        <header className="top">
          <button className="icon" type="button" ref={menuButton} onClick={() => setOpen(true)} aria-label="Open the list of ideas" aria-expanded={open}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 7h16M4 12h16M4 17h10" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
            </svg>
          </button>
          <a className="brand" href="#/">
            <Mark />
            Idea Grill
          </a>
        </header>

        {down && <Banner label="Not connected" text={notConnected(onThisComputer())} />}
        {status?.mode === "demo" && status.block && <Banner label="Examples only" text={status.block} />}
        {status?.mode === "rules" && <Banner label={isPublic ? "No AI · public copy" : "No AI"} text={noAiNote(isPublic)} />}
        {status?.mode === "fake" && (
          <Banner label="Scripted test run" text="Nothing here was researched. The answers come from a script, so the app can be tried without an AI service." />
        )}

        <main>{screen}</main>
      </div>
    </div>
  );
}
