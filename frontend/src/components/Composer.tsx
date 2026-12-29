import { type FormEvent, type KeyboardEvent, type ReactNode, type RefObject, useRef } from "react";
import { useGrow } from "./grow";

type Props = {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  placeholder: string;
  max: number;
  disabled?: boolean;
  canSend?: boolean;
  sendLabel?: string;
  box?: RefObject<HTMLTextAreaElement | null>;
  /** What sits beside the send button: a hint, or extra fields. */
  children?: ReactNode;
};

/** The message box. Enter sends, Shift and Enter makes a new line. */
export function Composer({ id, label, value, onChange, onSend, placeholder, max, disabled = false, canSend = true, sendLabel = "Send", box, children }: Props) {
  const own = useRef<HTMLTextAreaElement>(null);
  const field = box ?? own;
  useGrow(field, value);

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (!disabled && canSend) onSend();
  }

  function keys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) submit(event);
  }

  return (
    <form className="composer" onSubmit={submit} noValidate>
      <label className="sr" htmlFor={id}>
        {label}
      </label>
      <textarea id={id} ref={field} rows={1} value={value} maxLength={max} disabled={disabled} placeholder={placeholder} onChange={(event) => onChange(event.target.value)} onKeyDown={keys} />
      <div className="composer-row">
        <div className="composer-extra">{children}</div>
        <button className="send" type="submit" disabled={disabled || !canSend} aria-label={sendLabel} title={sendLabel}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 19V5M6 11l6-6 6 6" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </button>
      </div>
    </form>
  );
}
