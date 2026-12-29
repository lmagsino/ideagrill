"""Start the app: python -m ideagrill"""

import os

import uvicorn

from .config import Settings, load
from .main import create_app


def start_line(settings: Settings, port: int) -> str:
    if settings.public:
        mode = "public copy: no AI, nothing kept"
    elif settings.ai == "fake":
        mode = "scripted test run"
    elif settings.ai == "demo":
        mode = "examples only"
    elif settings.live and settings.ai != "rules":
        mode = "live"
    else:
        mode = "no AI: fixed questions and rules"
    return f"Idea Grill: http://127.0.0.1:{port}  ({mode})"


def main() -> None:
    port = int(os.environ.get("IDEAGRILL_PORT", "8787"))
    settings = load()
    print(start_line(settings, port), flush=True)
    # This computer only. The app has no login, so it must not be reachable from the network.
    uvicorn.run(create_app(settings), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
