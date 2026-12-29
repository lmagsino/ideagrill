"""Start the app: python -m ideagrill"""

import os

import uvicorn

from .config import load
from .main import create_app


def main() -> None:
    port = int(os.environ.get("IDEAGRILL_PORT", "8787"))
    settings = load()
    mode = "scripted test run" if settings.ai == "fake" else "live" if settings.live else "examples only, no API key"
    print(f"Idea Grill: http://127.0.0.1:{port}  ({mode})", flush=True)
    # This computer only. The app has no login, so it must not be reachable from the network.
    uvicorn.run(create_app(settings), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
