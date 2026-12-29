"""Open a public web page and look for a quote on it.

Used on a pasted AI reply: a quote that is not on its page is never shown as evidence.
"""

import html
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit

import httpx

MAX_BYTES = 2_000_000
MAX_HOPS = 4
TIMEOUT = 15.0
MIN_QUOTE = 12
_REDIRECT = (301, 302, 303, 307, 308)
# Says what it is. A site that refuses a program is left alone: its quote is then reported as not checked.
_AGENT = "IdeaGrill/0.1 (a personal tool that opens a page once to check a quote)"
_SAME = (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), ("\u00a0", " "))


def is_public(url: str, resolve=socket.getaddrinfo) -> bool:
    """True only for an http(s) address on a normal port whose name resolves to public addresses and nothing else.

    The address is checked before each request, not pinned to the connection. That stops a pasted link or a redirect
    from reaching this computer or its network. It is not a defence against a name server that lies between the two.
    """
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        return False
    if port not in (None, 80, 443):
        return False
    try:
        found = resolve(parts.hostname, port or (443 if parts.scheme == "https" else 80), type=socket.SOCK_STREAM)
        addresses = [ipaddress.ip_address(str(info[4][0]).split("%")[0]) for info in found]
    except (OSError, ValueError):
        return False
    # An IPv4 address written inside an IPv6 one is judged as the IPv4 address it is.
    addresses = [getattr(address, "ipv4_mapped", None) or address for address in addresses]
    return bool(addresses) and all(address.is_global for address in addresses)


def _plain(text: str) -> str:
    text = html.unescape(text)
    for odd, usual in _SAME:
        text = text.replace(odd, usual)
    return re.sub(r"\s+", " ", text).strip().casefold()


def text_of(raw: str) -> str:
    """A page's words, lower case, with scripts, styles and tags taken out."""
    raw = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", raw)
    return _plain(re.sub(r"(?s)<[^>]+>", " ", raw))


def find(page_text: str, quote: str) -> str:
    """found, missing or short. A quote cut with dots must have every part on the page."""
    parts = [part for part in (_plain(piece).strip(" \"'") for piece in re.split(r"\.{3,}|…", quote or "")) if part]
    if not parts or max(len(part) for part in parts) < MIN_QUOTE:
        return "short"
    return "found" if all(part in page_text for part in parts) else "missing"


def read(url: str, client: httpx.Client | None = None, resolve=socket.getaddrinfo) -> str | None:
    """The page as plain text, or None when it would not open as text. Redirects are followed by hand, each one checked."""
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT, headers={"User-Agent": _AGENT, "Accept": "text/html,*/*;q=0.5"})
    try:
        for _hop in range(MAX_HOPS):
            if not is_public(url, resolve):
                return None
            with client.stream("GET", url, follow_redirects=False) as response:
                if response.status_code in _REDIRECT and response.headers.get("location"):
                    url = urljoin(url, response.headers["location"])
                    continue
                kind = response.headers.get("content-type", "")
                if response.status_code != 200 or not kind.startswith(("text/", "application/xhtml")):
                    return None
                body = b""
                for chunk in response.iter_bytes():
                    body += chunk
                    if len(body) >= MAX_BYTES:
                        break
                return text_of(body[:MAX_BYTES].decode(response.encoding or "utf-8", "replace"))
        return None
    except (httpx.HTTPError, OSError, ValueError, LookupError):
        return None
    finally:
        if own:
            client.close()
