"""Open every page the saved examples cite and look for each quote on it.

Run by hand from the backend folder:  .venv/bin/python tools/check_quotes.py
It reads public pages. It makes no AI call and costs nothing.
"""

import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[2] / "examples" / "src"
BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


def plain(text: str) -> str:
    text = html.unescape(text).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip()


def page_text(url: str) -> str:
    fetched = subprocess.run(["curl", "-sL", "--max-time", "40", "-A", BROWSER, url], capture_output=True)
    raw = fetched.stdout.decode("utf-8", "replace")
    raw = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", raw)
    return plain(re.sub(r"(?s)<[^>]+>", " ", raw))


def look(url: str, quotes: list[str], pages: dict[str, str]) -> dict[str, str]:
    """found, MISSING or NOT OPENED for each quote. Some sites answer a script with a browser check now and then, so try three times."""
    wanted = [plain(quote) for quote in quotes]
    for attempt in range(3):
        if url not in pages or not all(quote in pages[url] for quote in wanted):
            if attempt:
                time.sleep(5)
            pages[url] = page_text(url)
        if all(quote in pages[url] for quote in wanted):
            break
    blocked = len(pages[url]) < 600
    return {quote: "found" if plain(quote) in pages[url] else ("NOT OPENED" if blocked else "MISSING") for quote in quotes}


def main() -> int:
    pages: dict[str, str] = {}
    counts = {"found": 0, "MISSING": 0, "NOT OPENED": 0}
    for path in sorted(SOURCES.glob("*.json")):
        source = json.loads(path.read_text(encoding="utf-8"))
        print(f"\n{source['slug']}")
        by_page: dict[str, list[str]] = {}
        for part in source["research"].values():
            for finding in part.get("findings", []):
                by_page.setdefault(finding["url"], []).append(finding["quote"])
        for url, quotes in by_page.items():
            for quote, state in look(url, quotes, pages).items():
                counts[state] += 1
                print(f"  {state:<10}  {quote[:64]!r}  {url}")
    print(f"\n{counts['found']} found, {counts['MISSING']} missing, {counts['NOT OPENED']} on pages that would not open.")
    return 1 if counts["MISSING"] or counts["NOT OPENED"] else 0


if __name__ == "__main__":
    sys.exit(main())
