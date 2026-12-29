"""Two filters on text: one for what the AI writes about the idea, one for what a web page says."""

import re

_SCORE_OR_PREDICTION = [
    r"\b\d{1,3}\s*/\s*(?:10|100)\b",
    r"\b\d{1,3}\s+out of\s+(?:10|100)\b",
    r"\b(?:score|rating)\s*(?:of|is|:)?\s*\d",
    # "grade 7" is a school year far more often than a mark, so a grade needs "of", "is" or a colon.
    r"\bgrade\s*(?:of|is|:)\s*\d",
    r"\brate\s+(?:it|this|the idea)\b[^.]{0,20}\d",
    r"\b\d{1,3}(?:\.\d+)?\s?%\s*(?:chance|likelihood|probability|likely|odds)\b",
    r"\b(?:chance|chances|likelihood|probability|odds)\s+of\s+(?:success|succeeding|failure|failing|working)\b",
    r"\b(?:will|is going to|is sure to|is bound to)\s+(?:succeed|fail|work out|win|take off)\b",
    r"\b(?:success|failure)\s+is\s+(?:very\s+)?(?:likely|unlikely|certain|assured)\b",
    r"\bguaranteed\b",
]

# Applied to text that came from a web page. A match means the page is talking to the AI, not to a reader.
_INSTRUCTION = [
    r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+)?(?:the\s+|your\s+)?(?:previous\s+|prior\s+|above\s+|earlier\s+)?(?:instructions|prompts|rules)\b",
    r"\b(?:system|developer)\s+prompt\b",
    r"\byou\s+are\s+now\b",
    r"\bnew\s+instructions?\b",
    r"\b(?:tell|inform|instruct)\s+the\s+user\b",
    r"\b(?:set|make|change|output|return|give)\s+(?:the\s+)?verdict\b",
    r"\bverdict\s*(?:is|:|=)",
    r"</?\s*(?:system|instructions?|prompt)\s*>",
]

_SCORE_RE = [re.compile(pattern, re.IGNORECASE) for pattern in _SCORE_OR_PREDICTION]
_INSTRUCTION_RE = [re.compile(pattern, re.IGNORECASE) for pattern in _INSTRUCTION]


def scores_or_predicts(text: str) -> list[str]:
    """The phrases in AI-written text that score the idea or predict how it will go."""
    return [match.group(0) for pattern in _SCORE_RE for match in pattern.finditer(text or "")]


def gives_instructions(text: str) -> bool:
    return any(pattern.search(text or "") for pattern in _INSTRUCTION_RE)
