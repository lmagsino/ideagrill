import { type RefObject, useEffect, useRef } from "react";

const NEAR_PX = 140;
const SETTLE_MS = 500;

/**
 * Keep the newest message in view while the thread grows, the way a chat does.
 * Scrolling up to read turns it off. Scrolling back to the end turns it on again.
 * `key` names the open conversation, and is null until its thread is on the page.
 */
export function useFollow(thread: RefObject<HTMLElement | null>, key: string | null): RefObject<boolean> {
  const stuck = useRef(true);

  useEffect(() => {
    const node = thread.current;
    if (key === null || !node) return;
    stuck.current = true;
    const page = document.documentElement;
    // Opening a conversation moves the page by itself. Only scrolling after that is the reader's own.
    const settled = performance.now() + SETTLE_MS;
    const scrolled = () => {
      if (performance.now() < settled) return;
      stuck.current = window.innerHeight + window.scrollY >= page.scrollHeight - NEAR_PX;
    };
    window.addEventListener("scroll", scrolled, { passive: true });
    const watcher = new ResizeObserver(() => {
      if (stuck.current) window.scrollTo(0, page.scrollHeight);
    });
    watcher.observe(node);
    return () => {
      window.removeEventListener("scroll", scrolled);
      watcher.disconnect();
    };
  }, [thread, key]);

  return stuck;
}
