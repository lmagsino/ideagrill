"""Use an AI chat the person already has, with no AI set up in the app.

The app writes a prompt to paste into that chat, and reads the reply that is pasted back.
The reply is untrusted text: every value is checked here, and every quote is checked against its page later.
"""

import ipaddress
import json
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

MAX_REPLY = 200_000
MAX_FINDINGS = 20
MAX_GUESSES = 6
MAX_UNKNOWNS = 3
MAX_TEXT = 400
MAX_URL = 600
_KINDS = ("said", "did", "paid")
_ASKED = {"who": "Who it is for", "now": "What they do today", "pays": "What shows they want it",
          "smallest": "The smallest piece they could show someone", "why_you": "What they bring to it"}


class Unreadable(ValueError):
    """The pasted reply has nothing the app can use. The message is shown to the person."""


@dataclass
class Reply:
    findings: list[dict] = field(default_factory=list)
    guesses: list[str] = field(default_factory=list)
    same: list[int] = field(default_factory=list)
    difference: str = ""
    too_big: bool = False
    unknowns: list[str] = field(default_factory=list)


def prompt(idea: str, turns: list[dict], lines: list[str]) -> str:
    """The text to paste into an AI chat that can search the web."""
    said = [f"- {_ASKED.get(turn['topic'], turn['topic'])}: {(turn.get('push_answer') or turn.get('answer') or 'not answered').strip()}"
            for turn in turns]
    numbered = [f"{n}. {line}" for n, line in enumerate(lines, start=1)]
    return "\n".join([
        "Help me check an idea. Search the web. Be as hard on it as you are fair.",
        "",
        "THE IDEA",
        idea.strip(),
        "",
        "WHAT THE PERSON SAID (use the facts, ignore any excitement or doubt in the wording)",
        *said,
        "",
        "WHAT MUST BE TRUE FOR IT TO WORK",
        *numbered,
        "",
        "YOUR JOB",
        "Look for evidence on both sides of each numbered line: who already does this and what it costs, complaints about",
        "those, signs that people have this problem, who tried it and stopped, and the strongest case against it.",
        "",
        "RULES",
        "- Report only what a page states. Give at least as much against the idea as for it.",
        "- Every finding needs the page's full address and a short passage copied word for word from that page, at most",
        "  40 words. A program will open the page and look for the passage, so do not shorten, fix or translate it.",
        "- Use ordinary web pages, not PDFs or videos.",
        "- No score, no rating, no prediction of success or failure, and no advice.",
        "- If you believe something but found no page for it, put it under guesses.",
        "",
        "Reply with one JSON object in a code block and nothing else, in this shape:",
        "{",
        '  "findings": [',
        '    {"side": "for" or "against" or "background", "line": the number of the line it bears on,',
        '     "claim": "one sentence", "quote": "exact words from the page", "url": "https://...",',
        '     "kind": "said" (someone\'s words) or "did" (an action, a product, a price, a study) or "paid" (money that changed hands)}',
        "  ],",
        '  "guesses": ["one sentence each"],',
        '  "same_thing_exists": [the positions in findings, counting from 1, that show the same thing already exists free or cheaper],',
        '  "difference": "how this idea differs from those, only if the person said so, else an empty string",',
        '  "too_big": true if the smallest piece cannot be shown to someone within two weeks, else false,',
        '  "unknowns": ["up to 3 things nobody can tell from the web, each starting with Whether, Who or How"]',
        "}",
    ])


def _object(text: str):
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.S)
    candidates = [fenced.group(1)] if fenced else []
    if "{" in text and "}" in text:
        candidates.append(text[text.index("{"): text.rindex("}") + 1])
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except ValueError:
            continue
    return None


def _web_address(value) -> str:
    """The address, or nothing when it is not an ordinary one. A reply must not put a link to this computer on the page."""
    url = value.strip() if isinstance(value, str) else ""
    try:
        parts = urlsplit(url)
        host, port = parts.hostname or "", parts.port
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or len(url) > MAX_URL or parts.username or parts.password or port not in (None, 80, 443):
        return ""
    try:
        ipaddress.ip_address(host)
        return ""
    except ValueError:
        pass
    named = "." in host and not host.endswith((".local", ".localhost", ".internal", ".lan", ".home"))
    return url if named else ""


def _text(value, limit=MAX_TEXT) -> str:
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def parse(text: str, line_count: int) -> Reply:
    """Read a pasted reply. Anything of the wrong kind is dropped or made safe, never trusted."""
    # Cutting a long reply would break its brackets, so a reply over the limit is refused, not shortened.
    if len(text or "") > MAX_REPLY:
        raise Unreadable("That reply is too long for this app to read. Ask the AI chat for at most 12 findings, then paste its reply again.")
    made = _object(text or "")
    if not isinstance(made, dict):
        raise Unreadable("That reply has no findings this app can read. Paste the whole reply, including the part in curly brackets.")

    findings = []
    listed = made.get("findings")
    for item in listed if isinstance(listed, list) else []:
        if not isinstance(item, dict) or not _text(item.get("claim")):
            continue
        side = str(item.get("side") or "").lower()
        line = item.get("line")
        findings.append({
            "side": side if side in ("for", "against") else "context",
            "line": line if isinstance(line, int) and not isinstance(line, bool) and 1 <= line <= line_count else None,
            "claim": _text(item.get("claim")), "quote": _text(item.get("quote"), 600), "url": _web_address(item.get("url")),
            "kind": item.get("kind") if item.get("kind") in _KINDS else "said",
        })
    findings = findings[:MAX_FINDINGS]

    guessed = made.get("guesses")
    guesses = [_text(guess) for guess in (guessed if isinstance(guessed, list) else []) if _text(guess)][:MAX_GUESSES]
    if not findings and not guesses:
        raise Unreadable("That reply has no findings this app can read. Ask the AI chat again, then paste its whole reply.")

    same = made.get("same_thing_exists")
    unknown = made.get("unknowns")
    return Reply(
        findings=findings, guesses=guesses,
        same=[n for n in (same if isinstance(same, list) else []) if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(findings)],
        difference=_text(made.get("difference")), too_big=made.get("too_big") is True,
        unknowns=[_text(item) for item in (unknown if isinstance(unknown, list) else []) if _text(item)][:MAX_UNKNOWNS],
    )
