"""Serving the built page, and answering only this computer's own page."""

import hashlib
import mimetypes
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from starlette.datastructures import Headers, MutableHeaders

from .config import ROOT

WEB = ROOT / "frontend" / "dist"
OWN_NAMES = ("127.0.0.1", "localhost", "::1")
NOT_BUILT = "The page is not built yet. In the frontend folder run: npm install, then npm run build. Then reload this page."
SAFETY = {
    # Text from web pages is shown on this page. If any of it ever got through as markup, the browser still runs no script but the app's own.
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; "
                               "base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
_ROOT_FILES = ("theme.js",)
_READS = ("GET", "HEAD", "OPTIONS")


def _name(address: str, has_scheme: bool) -> str | None:
    try:
        return urlsplit(address if has_scheme else f"//{address}").hostname
    except ValueError:
        return None


def refusal(method: str, headers: Headers, public: bool = False) -> tuple[int, str] | None:
    """Why a request is turned away, or None."""
    host = _name(headers.get("host", ""), has_scheme=False)
    if not public and host not in OWN_NAMES:
        return 400, "This app only answers on the computer it runs on."
    if method in _READS:
        return None
    origin = headers.get("origin")
    if origin is not None:
        sender = _name(origin, has_scheme=True)
        if public:
            # The public copy has no fixed name, so a post must come from a page served under the name it was sent to.
            # A host may keep that name in X-Forwarded-Host. A page on another site cannot set that header.
            served_as = {host, _name(headers.get("x-forwarded-host", ""), has_scheme=False)} - {None}
            refused = sender not in served_as
        else:
            refused = sender not in OWN_NAMES
        if refused:
            return 403, "This request came from another site, so it was refused."
    # A plain form on another site can post without asking first, but it cannot send JSON.
    if not headers.get("content-type", "").lower().startswith("application/json"):
        return 415, "This app only takes JSON."
    return None


class Guard:
    """The app has no login and can spend money, so it must not answer anything but its own page.

    Binding to 127.0.0.1 keeps other computers out. It does not keep out a web page open in this computer's browser,
    which can still send requests here. The name and origin checks do.
    """

    def __init__(self, app, public: bool = False):
        self.app = app
        # The public copy can spend nothing and keeps nothing, so it may answer under any name. Posts stay same-site.
        self.public = public

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        refused = refusal(scope["method"], Headers(scope=scope), self.public)
        if refused:
            status, message = refused
            return await JSONResponse({"message": message}, status_code=status, headers=SAFETY)(scope, receive, send)

        async def with_safety(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in SAFETY.items():
                    headers.setdefault(name, value)
            await send(message)

        await self.app(scope, receive, with_safety)


def _path(folder: Path, name: str) -> Path:
    path = folder / name
    # A bare file name only, so a request cannot climb out of the folder.
    if Path(name).name != name or name.startswith(".") or not path.is_file():
        raise HTTPException(404, "Not found.")
    return path


def _file(folder: Path, name: str) -> FileResponse:
    return FileResponse(_path(folder, name))


def _fresh(path: Path) -> Response:
    """A file that keeps its name from one build to the next: the browser asks each time whether it changed.

    The tag is made from the content on purpose. FileResponse makes it from the file's date and size, and a host
    can give every file one date: two builds of the page are the same size, so the old page would pass as current
    while pointing at files the new build no longer has.
    """
    said = path.read_bytes()
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    tag = hashlib.sha256(said).hexdigest()[:32]
    return Response(said, media_type=kind, headers={"Cache-Control": "no-cache", "ETag": f'"{tag}"'})


def add_page(app: FastAPI, web: Path) -> None:
    @app.get("/")
    def page():
        index = web / "index.html"
        if not index.is_file():
            return PlainTextResponse(NOT_BUILT, status_code=503)
        return _fresh(index)

    @app.get("/assets/{name}")
    def asset(name: str):
        return _file(web / "assets", name)

    @app.get("/{name}")
    def root_file(name: str):
        if name not in _ROOT_FILES:
            raise HTTPException(404, "Not found.")
        return _fresh(_path(web, name))
