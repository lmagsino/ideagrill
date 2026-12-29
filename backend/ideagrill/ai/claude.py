"""The real AI: Claude through the Anthropic SDK."""

import json
import os
import re

from .. import prompts
from .base import Ask, Brief, Check, Draft, Finding, Judgement, Profile, Research, Review, Source, Usage

API_ADDRESS = "https://api.anthropic.com"
SEARCH_TOOL = {"type": "web_search_20260318", "name": "web_search"}
_MAX_RESUMES = 3
_MARKER = re.compile(r"^[\s\-*•]*(FOR|AGAINST|NOTE|GUESS)\s*(\d+)?\s*\**\s*:\s*\**\s*")
_SIDES = {"FOR": "for", "AGAINST": "against", "NOTE": "context"}


class AIError(Exception):
    """The AI gave no usable answer. The message is safe to show, and `usage` is what the failed call still cost."""

    def __init__(self, message: str, usage: Usage | None = None):
        super().__init__(message)
        self.usage = usage or Usage()


def usage_of(response: dict) -> Usage:
    used = response.get("usage") or {}
    tools = used.get("server_tool_use") or {}
    # Cache tokens are counted as plain input. The app sets no cache, and over-counting is the safe side for a limit.
    tokens_in = sum(used.get(key) or 0 for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return Usage(tokens_in, used.get("output_tokens") or 0, tools.get("web_search_requests") or 0)


def _add(total: Usage, more: Usage) -> None:
    total.input_tokens += more.input_tokens
    total.output_tokens += more.output_tokens
    total.searches += more.searches


def _web_citations(block: dict) -> list[dict]:
    return [c for c in block.get("citations") or []
            if c.get("type") == "web_search_result_location" and c.get("url") and (c.get("cited_text") or "").strip()]


def _lines(blocks: list[dict]):
    """Each line of the answer with the citations attached to it. A line can span several text blocks."""
    text, cited = [], []
    for block in blocks:
        if block.get("type") != "text":
            # A search sits between what was said before it and after it, so it ends the line.
            if text:
                yield "".join(text), cited
                text, cited = [], []
            continue
        citations = _web_citations(block)
        for i, piece in enumerate((block.get("text") or "").split("\n")):
            if i:
                yield "".join(text), cited
                text, cited = [], []
            text.append(piece)
            if piece.strip():
                cited.extend(citations)
    yield "".join(text), cited


def parse_research(blocks: list[dict]) -> Research:
    """Read a research answer. Links and quotes are copied from the search tool's own records, never from typed text."""
    found = Research()
    seen = set()
    for block in blocks:
        if block.get("type") == "server_tool_use" and block.get("name") == "web_search":
            query = (block.get("input") or {}).get("query")
            if query:
                found.queries.append(str(query))
        elif block.get("type") == "web_search_tool_result" and isinstance(block.get("content"), list):
            for page in block["content"]:
                if page.get("type") == "web_search_result" and page.get("url") and page["url"] not in seen:
                    seen.add(page["url"])
                    found.sources.append(Source(url=page["url"], title=page.get("title") or "", page_age=page.get("page_age")))

    for text, cited in _lines(blocks):
        marker = _MARKER.match(text)
        body = " ".join((text[marker.end():] if marker else text).split()).strip("* ")
        if not body:
            continue
        kind = marker.group(1) if marker else None
        if kind == "GUESS" or (kind and not cited):
            found.guesses.append(body)
        elif cited:
            side = _SIDES.get(kind, "context")
            line = int(marker.group(2)) if marker and marker.group(2) and side != "context" else None
            found.findings.append(Finding(claim=body, quote=cited[0]["cited_text"].strip(), url=cited[0]["url"], side=side, line=line))
    return found


class ClaudeAI:
    def __init__(self, api_key: str, model: str, client=None):
        if client is None:
            import anthropic

            # The SDK also reads a base address, extra headers and credentials from the shell. On a machine set up for
            # other work those could send this app's calls somewhere else, so they are cleared for this process.
            for name in ("ANTHROPIC_BASE_URL", "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY"):
                os.environ.pop(name, None)
            client = anthropic.Anthropic(api_key=api_key, base_url=API_ADDRESS, timeout=240.0, max_retries=2)
        self._client = client
        self._model = model

    def _create(self, **request) -> tuple[object, dict]:
        response = self._client.messages.create(model=self._model, **request)
        return response, response.to_dict()

    def _structured(self, system: str, payload: dict, schema: dict, *, effort: str, max_tokens: int) -> tuple[dict, Usage]:
        total = Usage()
        for _attempt in range(2):
            _, response = self._create(
                max_tokens=max_tokens, system=system,
                messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
                output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            )
            _add(total, usage_of(response))
            reason = response.get("stop_reason")
            if reason == "refusal":
                raise AIError("The AI declined this request.", total)
            if reason == "max_tokens":
                raise AIError("The AI's answer was cut short.", total)
            if reason == "end_turn":
                texts = [block.get("text") or "" for block in response.get("content") or [] if block.get("type") == "text"]
                try:
                    answer = json.loads(texts[-1])
                    if isinstance(answer, dict):
                        return answer, total
                except (IndexError, ValueError):
                    pass
            # schema_enforcement_failed, or JSON that does not parse: the docs say one resend can succeed.
        raise AIError("The AI's answer could not be read.", total)

    def ask(self, idea: str, profile: Profile, turns: list[dict], topic: str) -> Ask:
        asked = [{"topic": t["topic"], "question": t["question"], "answer": t.get("push_answer") or t.get("answer")} for t in turns]
        payload = {"idea": idea, "budget": profile.budget, "currency": profile.currency, "hours_a_week": profile.hours,
                   "skills": profile.skills, "asked_so_far": asked, "next_topic": topic}
        answer, usage = self._structured(prompts.GRILLER, payload, prompts.ASK_SCHEMA, effort="low", max_tokens=2000)
        return Ask(skip=bool(answer.get("skip")), question=str(answer.get("question") or ""), usage=usage)

    def review(self, topic: str, question: str, answer: str) -> Review:
        payload = {"topic": topic, "question": question, "answer": answer}
        read, usage = self._structured(prompts.REVIEWER, payload, prompts.REVIEW_SCHEMA, effort="low", max_tokens=2000)
        return Review(vague=bool(read.get("vague")), push=str(read.get("push") or ""), usage=usage)

    def brief(self, idea: str, profile: Profile, turns: list[dict]) -> Brief:
        answers = [{"topic": t["topic"], "question": t["question"], "answer": t.get("answer"),
                    "pushed": t.get("push"), "second_answer": t.get("push_answer")} for t in turns]
        payload = {"idea": idea, "budget": profile.budget, "currency": profile.currency, "hours_a_week": profile.hours,
                   "skills": profile.skills, "answers": answers}
        made, usage = self._structured(prompts.BRIEF_WRITER, payload, prompts.BRIEF_SCHEMA, effort="low", max_tokens=4000)
        return Brief(facts=[str(x) for x in made.get("facts") or []], person=str(made.get("person") or ""),
                     must_be_true=[str(x) for x in made.get("must_be_true") or []], usage=usage)

    def research(self, brief: dict, angle: str, max_searches: int) -> Research:
        from .base import ANGLES

        task = {"brief": brief, "search_angle": dict(ANGLES)[angle], "searches_allowed": max_searches}
        messages = [{"role": "user", "content": json.dumps(task, ensure_ascii=False)}]
        total, blocks = Usage(), []
        for _turn in range(_MAX_RESUMES + 1):
            left = max_searches - total.searches
            response, as_dict = self._create(
                max_tokens=8000, system=prompts.RESEARCHER, messages=messages,
                tools=[{**SEARCH_TOOL, "max_uses": left, "allowed_callers": ["direct"]}],
                output_config={"effort": "medium"},
            )
            _add(total, usage_of(as_dict))
            blocks.extend(as_dict.get("content") or [])
            reason = as_dict.get("stop_reason")
            if reason == "refusal":
                raise AIError("The AI declined this request.", total)
            # A paused turn is resumed by sending it back unchanged. With no searches left, stop and use what came back.
            if reason != "pause_turn" or total.searches >= max_searches:
                break
            messages.append({"role": "assistant", "content": response.content})
        found = parse_research(blocks)
        found.usage = total
        return found

    def check(self, claim: str, quote: str) -> Check:
        read, usage = self._structured(prompts.CHECKER, {"claim": claim, "passage": quote}, prompts.CHECK_SCHEMA, effort="low", max_tokens=1500)
        return Check(supported=bool(read.get("supported")), tag=str(read.get("tag") or "said"), usage=usage)

    def judge(self, brief: dict, profile: Profile, lines: list[dict], cards: list[dict]) -> Judgement:
        payload = {"brief": brief, "budget": profile.budget, "currency": profile.currency, "hours_a_week": profile.hours,
                   "skills": profile.skills, "must_be_true": lines, "cards": cards}
        made, usage = self._structured(prompts.JUDGE, payload, prompts.JUDGE_SCHEMA, effort="medium", max_tokens=8000)
        options = []
        for option in made.get("options") or []:
            row = {"name": option.get("name") or ""}
            for part in ("does", "price", "complaint"):
                row[part] = option.get(part) or ""
                # The schema has no "none", so 0 stands for a cell with no card.
                row[f"{part}_card"] = option.get(f"{part}_card") or None
            options.append(row)
        return Judgement(
            existing=[n for n in made.get("existing") or [] if isinstance(n, int)],
            difference=str(made.get("difference") or ""), fits=bool(made.get("fits")), detail=str(made.get("detail") or ""),
            unknowns=[str(x) for x in made.get("unknowns") or []], options=options,
            findings=[{"text": str(f.get("text") or ""), "cards": f.get("cards") or []} for f in made.get("findings") or []],
            usage=usage,
        )

    def write_test(self, brief: dict, profile: Profile, line: dict, today: str, last_day: str, problems: list[str]) -> Draft:
        payload = {"brief": brief, "budget": profile.budget, "currency": profile.currency, "hours_a_week": profile.hours,
                   "skills": profile.skills, "weakest_line": line, "today": today, "last_day": last_day,
                   "problems_with_the_last_try": problems}
        plan, usage = self._structured(prompts.TEST_WRITER, payload, prompts.TEST_SCHEMA, effort="low", max_tokens=3000)
        plan["currency"] = profile.currency
        return Draft(plan=plan, usage=usage)
