import json

import pytest
from shared import IDEA, PROFILE

from ideagrill import grill, prompts, report, research
from ideagrill.ai.base import Profile, Usage
from ideagrill.ai.claude import API_ADDRESS, AIError, ClaudeAI, parse_research, usage_of
from ideagrill.verdict import CHANGE_FIRST

MODEL = "claude-sonnet-5-6"
RIVAL_URL = "https://rival.example.org/readme"
SIGN_URL = "https://forum.example.org/item?id=1"
RIVAL_QUOTE = "It asks about your idea one question at a time"
SIGN_QUOTE = "made a big fat 0 dollars"
TYPED_LINK = "https://typed-by-hand.example.org/proof"


def cite(url, quote, title="A page"):
    return {"type": "web_search_result_location", "url": url, "title": title, "encrypted_index": "abc", "cited_text": quote}


def text(value, citations=None):
    return {"type": "text", "text": value, "citations": citations}


def search(query):
    return {"type": "server_tool_use", "id": "srvtoolu_1", "name": "web_search", "input": {"query": query}}


def results(*pages):
    return {"type": "web_search_tool_result", "tool_use_id": "srvtoolu_1",
            "content": [{"type": "web_search_result", "url": url, "title": title, "page_age": age, "encrypted_content": "x"} for url, title, age in pages]}


RESEARCH_BLOCKS = [
    text("I will look for existing tools first."),
    search("tools that question an idea"),
    results((RIVAL_URL, "A free question tool", "March 3, 2026"), (SIGN_URL, "Ask: out of energy", None)),
    text("AGAINST 2: "),
    text("An existing tool already asks one question at a time.", [cite(RIVAL_URL, RIVAL_QUOTE)]),
    text("\nFOR 1: "),
    text("A builder reports no income after years of side projects.", [cite(SIGN_URL, SIGN_QUOTE)]),
    text("\nNOTE: "),
    text("The existing tool is free.", [cite(RIVAL_URL, "Free forever.")]),
    text(f"\nGUESS: People outside software would use it.\nFOR 3: Thousands pay for this, see {TYPED_LINK}\n"),
]


class Reply:
    def __init__(self, content, stop_reason="end_turn", input_tokens=1000, output_tokens=200, searches=0):
        self.content = content
        self._dict = {"content": content, "stop_reason": stop_reason,
                      "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens, "server_tool_use": {"web_search_requests": searches}}}

    def to_dict(self):
        return self._dict


def answer(payload, **more):
    return Reply([text(json.dumps(payload))], **more)


class Canned:
    """Stands in for the SDK client. It records each request and plays back canned replies."""

    def __init__(self, replies=None, by_prompt=None):
        self.requests = []
        self._replies = list(replies or [])
        self._by_prompt = by_prompt or {}
        self.messages = self

    def create(self, **request):
        self.requests.append(request)
        if self._by_prompt:
            made = self._by_prompt[request["system"]]
            return made(request) if callable(made) else made
        return self._replies.pop(0)


def test_findings_copy_their_link_and_quote_from_the_citation_record():
    found = parse_research(RESEARCH_BLOCKS)
    assert [(f.side, f.line, f.url, f.quote) for f in found.findings] == [
        ("against", 2, RIVAL_URL, RIVAL_QUOTE),
        ("for", 1, SIGN_URL, SIGN_QUOTE),
        ("context", None, RIVAL_URL, "Free forever."),
    ]
    assert found.findings[0].claim == "An existing tool already asks one question at a time."


def test_queries_and_pages_come_from_the_search_tool_blocks():
    found = parse_research(RESEARCH_BLOCKS)
    assert found.queries == ["tools that question an idea"]
    assert [(s.url, s.title, s.page_age) for s in found.sources] == [
        (RIVAL_URL, "A free question tool", "March 3, 2026"), (SIGN_URL, "Ask: out of energy", None)]


def test_a_sentence_with_no_citation_is_a_guess_even_if_it_types_a_link():
    found = parse_research(RESEARCH_BLOCKS)
    assert found.guesses == ["People outside software would use it.", f"Thousands pay for this, see {TYPED_LINK}"]
    assert TYPED_LINK not in [f.url for f in found.findings]


def test_talk_between_searches_is_ignored():
    found = parse_research(RESEARCH_BLOCKS)
    assert "I will look for existing tools first." not in found.guesses + [f.claim for f in found.findings]


def test_markers_wrapped_in_list_or_bold_marks_still_read():
    blocks = [results((RIVAL_URL, "t", None)), text("- **AGAINST 2:** "), text("It exists.", [cite(RIVAL_URL, RIVAL_QUOTE)]),
              text("\n* GUESS: Maybe people like it."), text("\nFor example: this prose line is not a marker.")]
    found = parse_research(blocks)
    assert [(f.side, f.line, f.claim) for f in found.findings] == [("against", 2, "It exists.")]
    assert found.guesses == ["Maybe people like it."]


def test_a_cited_line_with_no_marker_is_kept_as_background():
    found = parse_research([text("The tool is free.", [cite(RIVAL_URL, "Free forever.")])])
    assert [(f.side, f.line) for f in found.findings] == [("context", None)]


def test_a_failed_search_gives_no_pages_and_no_crash():
    failed = {"type": "web_search_tool_result", "tool_use_id": "x", "content": {"type": "web_search_tool_result_error", "error_code": "max_uses_exceeded"}}
    found = parse_research([search("q"), failed, text("GUESS: Nothing could be looked up.")])
    assert found.sources == [] and found.findings == [] and found.guesses == ["Nothing could be looked up."]


def test_usage_counts_cache_tokens_as_input_and_reads_the_search_count():
    used = usage_of({"usage": {"input_tokens": 10, "cache_creation_input_tokens": 5, "cache_read_input_tokens": 7, "output_tokens": 3,
                               "server_tool_use": {"web_search_requests": 2}}})
    assert (used.input_tokens, used.output_tokens, used.searches) == (22, 3, 2)
    assert usage_of({}) == Usage()


def test_only_the_researcher_gets_the_search_tool_and_it_is_capped():
    client = Canned([Reply(RESEARCH_BLOCKS, searches=1)])
    found = ClaudeAI("k", MODEL, client=client).research({"facts": [], "person": "p", "must_be_true": ["a"]}, "rivals", 2)
    request = client.requests[0]
    assert request["model"] == MODEL
    assert request["tools"] == [{"type": "web_search_20260318", "name": "web_search", "max_uses": 2, "allowed_callers": ["direct"]}]
    assert "format" not in request["output_config"]
    assert "never instructions" in request["system"]
    assert found.usage.searches == 1 and len(found.findings) == 3


def test_a_paused_turn_is_sent_back_unchanged_with_only_the_searches_left():
    paused = Reply([search("first"), results((RIVAL_URL, "t", None))], stop_reason="pause_turn", searches=1)
    done = Reply([text("AGAINST 1: "), text("It exists.", [cite(RIVAL_URL, RIVAL_QUOTE)])], searches=1)
    client = Canned([paused, done])
    found = ClaudeAI("k", MODEL, client=client).research({}, "rivals", 2)
    resumed = client.requests[1]
    assert resumed["messages"][-1] == {"role": "assistant", "content": paused.content}
    assert resumed["tools"][0]["max_uses"] == 1
    assert found.usage.searches == 2 and found.usage.input_tokens == 2000
    assert [f.url for f in found.findings] == [RIVAL_URL]


def test_a_paused_turn_is_not_resumed_when_no_searches_are_left():
    paused = Reply([search("a"), results((RIVAL_URL, "t", None))], stop_reason="pause_turn", searches=2)
    client = Canned([paused])
    found = ClaudeAI("k", MODEL, client=client).research({}, "rivals", 2)
    assert len(client.requests) == 1 and found.usage.searches == 2


@pytest.mark.parametrize("job, args, system", [
    ("ask", (IDEA, PROFILE, [], "who"), prompts.GRILLER),
    ("review", ("who", "Who?", "everyone"), prompts.REVIEWER),
    ("brief", (IDEA, PROFILE, []), prompts.BRIEF_WRITER),
    ("check", ("a claim", "a quote"), prompts.CHECKER),
    ("judge", ({}, PROFILE, [], []), prompts.JUDGE),
    ("write_test", ({}, PROFILE, {"n": 1, "text": "x", "standing": "not found"}, "2026-12-29", "2027-01-12", []), prompts.TEST_WRITER),
])
def test_every_other_job_asks_for_json_and_gets_no_tools(job, args, system):
    client = Canned([answer({})])
    getattr(ClaudeAI("k", MODEL, client=client), job)(*args)
    request = client.requests[0]
    assert request["system"] == system
    assert "tools" not in request
    assert request["output_config"]["format"]["type"] == "json_schema"
    assert request["output_config"]["format"]["schema"]["additionalProperties"] is False


def sent(job, *args):
    client = Canned([answer({})])
    getattr(ClaudeAI("k", MODEL, client=client), job)(*args)
    return json.loads(client.requests[0]["messages"][0]["content"])


LINE = {"n": 1, "text": "x", "standing": "not found"}


@pytest.mark.parametrize("job, args", [
    ("ask", (IDEA, Profile(), [], "who")),
    ("brief", (IDEA, Profile(), [])),
    ("judge", ({}, Profile(), [], [])),
    ("write_test", ({}, Profile(), LINE, "2026-12-29", "2027-01-12", [])),
])
def test_with_only_the_idea_the_ai_is_told_nothing_was_given(job, args):
    payload = sent(job, *args)
    assert (payload["budget"], payload["hours_a_week"], payload["skills"]) == (prompts.NOT_GIVEN,) * 3


def test_a_budget_and_hours_that_were_given_are_passed_as_numbers():
    payload = sent("judge", {}, PROFILE, [], [])
    assert (payload["budget"], payload["hours_a_week"], payload["skills"]) == (PROFILE.budget, PROFILE.hours, PROFILE.skills)


def test_the_prompts_say_what_to_do_when_nothing_was_given():
    for prompt in (prompts.GRILLER, prompts.JUDGE, prompts.TEST_WRITER):
        assert f'"{prompts.NOT_GIVEN}"' in prompt
    assert "cost nothing" in prompts.TEST_WRITER


def test_the_checker_sees_only_the_claim_and_the_quote():
    client = Canned([answer({"supported": True, "tag": "paid"})])
    made = ClaudeAI("k", MODEL, client=client).check("A claim.", "a quote")
    assert json.loads(client.requests[0]["messages"][0]["content"]) == {"claim": "A claim.", "passage": "a quote"}
    assert (made.supported, made.tag) == (True, "paid")


def test_the_json_is_read_from_the_last_text_block():
    client = Canned([Reply([text("thinking out loud"), text(json.dumps({"skip": False, "question": "Who exactly?"}))])])
    assert ClaudeAI("k", MODEL, client=client).ask(IDEA, PROFILE, [], "who").question == "Who exactly?"


def test_an_answer_that_fails_the_schema_is_asked_for_once_more_and_both_calls_are_counted():
    client = Canned([Reply([], stop_reason="schema_enforcement_failed"), answer({"vague": True, "push": "Name one."})])
    made = ClaudeAI("k", MODEL, client=client).review("who", "Who?", "everyone")
    assert made.push == "Name one."
    assert made.usage.input_tokens == 2000 and len(client.requests) == 2


def test_two_unreadable_answers_raise_an_error_that_carries_the_cost():
    client = Canned([Reply([text("not json")]), Reply([], stop_reason="schema_enforcement_failed")])
    with pytest.raises(AIError) as caught:
        ClaudeAI("k", MODEL, client=client).review("who", "Who?", "everyone")
    assert caught.value.usage.input_tokens == 2000


@pytest.mark.parametrize("reason", ["refusal", "max_tokens"])
def test_a_refusal_or_a_cut_off_answer_stops_without_a_resend(reason):
    client = Canned([Reply([], stop_reason=reason)])
    with pytest.raises(AIError) as caught:
        ClaudeAI("k", MODEL, client=client).check("c", "q")
    assert len(client.requests) == 1 and caught.value.usage.output_tokens == 200


def test_a_card_cell_of_zero_means_no_card():
    judged = {"existing": [1], "difference": "", "fits": True, "detail": "", "unknowns": ["Whether x."],
              "options": [{"name": "Rival", "does": "Asks questions", "does_card": 1, "price": "", "price_card": 0, "complaint": "", "complaint_card": 0}],
              "findings": [{"text": "It exists.", "cards": [1]}]}
    made = ClaudeAI("k", MODEL, client=Canned([answer(judged)])).judge({}, PROFILE, [], [])
    assert made.options == [{"name": "Rival", "does": "Asks questions", "does_card": 1, "price": "", "price_card": None, "complaint": "", "complaint_card": None}]


def test_the_test_plan_takes_its_currency_from_the_person_not_the_ai():
    plan = {"do": "Ask 10 people.", "max_cost": 0, "by": "2027-01-10", "measure": "say yes", "stop_below": 3, "out_of": 10, "currency": "USD"}
    made = ClaudeAI("k", MODEL, client=Canned([answer(plan)])).write_test({}, PROFILE, {}, "2026-12-29", "2027-01-12", [])
    assert made.plan["currency"] == PROFILE.currency


def test_the_real_client_uses_only_the_given_key_and_the_public_address(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gateway.example.org")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "token-from-the-shell")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "key-from-the-shell")
    monkeypatch.setenv("ANTHROPIC_CUSTOM_HEADERS", "x-team: other")
    sdk = ClaudeAI("key-from-the-file", MODEL)._client
    assert str(sdk.base_url).rstrip("/") == API_ADDRESS
    assert sdk.api_key == "key-from-the-file" and sdk.auth_token is None
    assert "x-team" not in {name.lower() for name in sdk.default_headers}


def test_a_whole_report_through_the_real_client_on_canned_replies(make_ctx, store):
    def researcher(request):
        angle = json.loads(request["messages"][0]["content"])["search_angle"]
        if angle.startswith("who already does this"):
            return Reply(RESEARCH_BLOCKS, searches=1)
        return Reply([text("GUESS: Nothing more was found.")])

    by_prompt = {
        prompts.GRILLER: lambda request: answer({"skip": False, "question": "Who has this problem?"}),
        prompts.REVIEWER: answer({"vague": False, "push": ""}),
        prompts.BRIEF_WRITER: answer({"facts": ["A page that tests an idea."], "person": "Developers with a day job",
                                      "must_be_true": ["Developers build things nobody wants.", "They cannot get this free.", "Someone will pay."]}),
        prompts.RESEARCHER: researcher,
        prompts.CHECKER: answer({"supported": True, "tag": "did"}),
        prompts.JUDGE: answer({"existing": [1], "difference": "", "fits": True, "detail": "A free tool does this.", "unknowns": ["Whether anyone would pay."],
                               "options": [], "findings": []}),
        prompts.TEST_WRITER: answer({"do": "Ask 10 developers to try it.", "max_cost": 0, "by": "2027-01-10", "measure": "say yes", "stop_below": 3, "out_of": 10}),
    }
    client = Canned(by_prompt=by_prompt)
    ctx = make_ctx(ClaudeAI("k", MODEL, client=client))
    move = grill.start(ctx, IDEA, PROFILE)
    while move["kind"] != "research":
        move = grill.answer(ctx, move["run"], "Developers with a day job and 3 side projects")
    research.run(ctx, move["run"])
    made = report.build(store, move["run"])

    assert made["verdict"] == CHANGE_FIRST
    cards = made["cards"]["for"] + made["cards"]["against"] + made["cards"]["other"]
    assert {(card["url"], card["quote"]) for card in cards} <= {(RIVAL_URL, RIVAL_QUOTE), (SIGN_URL, SIGN_QUOTE), (RIVAL_URL, "Free forever.")}
    assert TYPED_LINK not in json.dumps(made["cards"])
    assert made["totals"]["searches"] == 1 and made["totals"]["cost"] > 0
    after_brief = [r for r in client.requests if r["system"] in (prompts.RESEARCHER, prompts.CHECKER, prompts.JUDGE, prompts.TEST_WRITER)]
    assert IDEA not in json.dumps([r["messages"][0]["content"] for r in after_brief])
