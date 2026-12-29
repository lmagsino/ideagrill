import json

import pytest

from ideagrill import bridge

IDEA = "A weekend repair corner in my neighbourhood."
TURNS = [
    {"topic": "who", "question": "Who is this for?", "answer": "everyone", "push": "Narrow it.", "push_answer": "The 40 households on my street"},
    {"topic": "now", "question": "What do they do today?", "answer": "They throw things away", "push": None, "push_answer": None},
    {"topic": "pays", "question": "What shows they want it?", "answer": "I don't know", "push": None, "push_answer": None},
]
LINES = ["People have this problem often enough to want it fixed.", "They cannot already get the same thing free or cheaper."]

FINDING = {"side": "against", "line": 2, "claim": "A repair café already runs in the next town.", "quote": "Repair Café meets every first Saturday",
           "url": "https://repair.example.org/about", "kind": "did"}
GOOD = {"findings": [FINDING], "guesses": ["Older neighbours would come."], "same_thing_exists": [1],
        "difference": "", "too_big": False, "unknowns": ["Whether volunteers would keep coming."]}


def test_the_prompt_carries_the_idea_the_final_answers_and_the_numbered_lines():
    text = bridge.prompt(IDEA, TURNS, LINES)
    assert IDEA in text
    assert "The 40 households on my street" in text and "everyone" not in text
    assert "They throw things away" in text and "I don't know" in text
    assert "1. People have this problem often enough to want it fixed." in text and "2. They cannot already" in text


def test_the_prompt_asks_for_exact_quotes_both_sides_and_no_score():
    text = bridge.prompt(IDEA, TURNS, LINES).lower()
    for must in ("word for word", "against", "no score", "guesses", '"findings"', '"quote"', '"url"', "search the web"):
        assert must in text, must


def test_a_clean_reply_is_read():
    made = bridge.parse(json.dumps(GOOD), len(LINES))
    assert made.findings == [FINDING]
    assert (made.guesses, made.same, made.difference, made.too_big) == (["Older neighbours would come."], [1], "", False)
    assert made.unknowns == ["Whether volunteers would keep coming."]


@pytest.mark.parametrize("wrap", [
    "Here is what I found:\n```json\n{}\n```\nLet me know if you want more.",
    "```\n{}\n```",
    "Sure! {} Hope that helps.",
])
def test_a_reply_with_talk_or_a_code_fence_around_it_is_still_read(wrap):
    made = bridge.parse(wrap.replace("{}", json.dumps(GOOD)), len(LINES))
    assert made.findings == [FINDING]


@pytest.mark.parametrize("text", ["", "I could not find anything.", "{not json}", "[1, 2]", json.dumps({"findings": [], "guesses": []}),
                                  json.dumps({"findings": "none"})])
def test_a_reply_with_nothing_to_use_is_refused_in_plain_words(text):
    with pytest.raises(bridge.Unreadable) as refused:
        bridge.parse(text, len(LINES))
    assert "reply" in str(refused.value)


def test_odd_values_are_made_safe_not_trusted():
    odd = {"findings": [
        {"side": "FOR", "line": "2", "claim": "  A claim.  ", "quote": "some exact words here", "url": "javascript:alert(1)", "kind": "proved"},
        {"side": "sideways", "line": 99, "claim": "Another claim.", "quote": "more exact words here", "url": "https://ok.example.org/x", "kind": "paid"},
        {"claim": 7, "quote": "x", "url": "https://ok.example.org/y"},
        "not a finding",
    ], "guesses": ["ok", 5, ""], "same_thing_exists": [2, 0, 99, "1"], "too_big": "yes", "unknowns": "none", "difference": 3}
    made = bridge.parse(json.dumps(odd), len(LINES))
    first, second = made.findings
    assert (first["side"], first["line"], first["claim"], first["url"], first["kind"]) == ("for", None, "A claim.", "", "said")
    assert (second["side"], second["line"], second["kind"]) == ("context", None, "paid")
    assert (made.guesses, made.same, made.too_big, made.unknowns, made.difference) == (["ok"], [2], False, [], "")


def test_a_very_long_reply_is_capped():
    many = {"findings": [{**FINDING, "claim": f"Claim {n}. " + "x" * 2000} for n in range(60)], "guesses": [f"g{n}" for n in range(60)]}
    made = bridge.parse(json.dumps(many), len(LINES))
    assert len(made.findings) == bridge.MAX_FINDINGS and len(made.guesses) == bridge.MAX_GUESSES
    assert all(len(finding["claim"]) <= bridge.MAX_TEXT for finding in made.findings)


def test_a_reply_over_the_size_limit_is_refused_not_cut():
    with pytest.raises(bridge.Unreadable) as refused:
        bridge.parse(json.dumps(GOOD) + " " * bridge.MAX_REPLY, len(LINES))
    assert "too long" in str(refused.value)


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:8787/api/runs", "http://localhost/admin", "http://[::1]/", "http://10.0.0.5/", "http://router/",
    "https://user:pw@ok.example.org/x", "https://ok.example.org:8443/x", "http://printer.local/", "https://",
])
def test_an_address_that_is_not_an_ordinary_web_address_is_never_kept_as_a_link(url):
    made = bridge.parse(json.dumps({"findings": [{**FINDING, "url": url}]}), len(LINES))
    assert made.findings[0]["url"] == ""


@pytest.mark.parametrize("url", ["https://ok.example.org/x?y=1", "http://ok.example.org", "https://sub.ok.example.org:443/a"])
def test_an_ordinary_web_address_is_kept(url):
    assert bridge.parse(json.dumps({"findings": [{**FINDING, "url": url}]}), len(LINES)).findings[0]["url"] == url
