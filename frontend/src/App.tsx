import { useEffect, useState } from "react";
import { api } from "./api";
import { Home } from "./screens/Home";
import { Past } from "./screens/Past";
import { ExamplePage, RunPage } from "./screens/Run";
import type { Status } from "./types";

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

function Banner({ label, text }: { label: string; text: string }) {
  return (
    <div className="note">
      <div className="wrap">
        <p>
          <span className="label">{label}</span>
          {text}
        </p>
      </div>
    </div>
  );
}

export function App() {
  const route = useRoute();
  const where = route.join("/");
  const [status, setStatus] = useState<Status | null>(null);
  const [down, setDown] = useState(false);
  const [theme, setTheme] = useState(document.documentElement.dataset.theme === "dark" ? "dark" : "light");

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

  let screen = <Home status={status} />;
  if (route[0] === "run" && route[1]) screen = <RunPage id={route[1]} view={route[2] ?? ""} status={status} />;
  else if (route[0] === "example" && route[1]) screen = <ExamplePage slug={route[1]} view={route[2] ?? ""} status={status} />;
  else if (route[0] === "past") screen = <Past />;

  return (
    <>
      <header className="wrap bar">
        <a className="brand" href="#/">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <g fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
              <path d="M4.5 16.5 14.5 4.5" />
              <path d="M9 19.5 19.5 7" />
              <path d="M14 21.5 21.5 12.5" />
            </g>
          </svg>
          Idea Grill
        </a>
        <nav className="bar-right" aria-label="Main">
          {status && status.mode !== "demo" && (
            <a className="link" href="#/past">
              Past reports
            </a>
          )}
          <button className="btn ghost" type="button" onClick={switchTheme} aria-label="Switch between light and dark">
            {theme === "dark" ? "Light" : "Dark"}
          </button>
        </nav>
      </header>

      {down && <Banner label="Not connected" text="The app's server did not answer. Start it, then reload this page." />}
      {status?.mode === "demo" && status.block && <Banner label="Examples only" text={status.block} />}
      {status?.mode === "fake" && (
        <Banner label="Scripted test run" text="Nothing here was researched. The answers come from a script, so the app can be tried without an AI service." />
      )}

      <main>{screen}</main>

      <footer className="wrap narrow">
        <p>Idea Grill never gives a score and never predicts success.</p>
      </footer>
    </>
  );
}
