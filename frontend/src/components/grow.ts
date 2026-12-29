import { type RefObject, useLayoutEffect } from "react";

/** Make a text box as tall as what is typed in it. */
export function useGrow(box: RefObject<HTMLTextAreaElement | null>, value: string): void {
  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [box, value]);
}
