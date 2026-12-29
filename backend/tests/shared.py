from datetime import datetime

from ideagrill.ai.base import Profile

NOW = datetime(2026, 12, 29, 9, 0, 0)
TODAY = NOW.date()
IDEA = "A web page that asks hard questions about your idea and ends with one small test."
PROFILE = Profile(budget=5000, currency="PHP", hours=6, skills="coding, writing")
