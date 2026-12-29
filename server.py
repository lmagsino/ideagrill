"""The public copy's entry point, for a web host that looks for `app` in this file.

Only the public copy is ever hosted: no AI, no key, nothing kept on the server. The full app keeps every idea in one
file and has no login, so on the open web each visitor would see everyone's ideas.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from ideagrill.config import Settings  # noqa: E402
from ideagrill.main import create_app  # noqa: E402

# The settings are made here and never read from the host, so nothing set there can switch on the AI or the run routes.
app = create_app(Settings(public=True))
