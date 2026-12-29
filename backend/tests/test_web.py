import pytest
from fastapi.testclient import TestClient

from ideagrill.ai.fake import FakeAI
from ideagrill.config import Settings
from ideagrill.main import create_app

HERE = "http://127.0.0.1:8787"
NEW_RUN = {"idea": "A page that tests an idea", "budget": 5000, "currency": "PHP", "hours": 6, "skills": ""}
PAGE = "<!doctype html><title>Idea Grill</title><div id=root></div>"


def web_client(tmp_path, built=True, base_url=HERE):
    dist = tmp_path / "dist"
    if built:
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text(PAGE, encoding="utf-8")
        (dist / "theme.js").write_text("// theme", encoding="utf-8")
        (dist / "assets" / "app-abc123.js").write_text("console.log(1)", encoding="utf-8")
        (tmp_path / "secret.txt").write_text("not for the web", encoding="utf-8")
    app = create_app(settings=Settings(db_path=str(tmp_path / "runs.db")), ai=FakeAI(), mode="fake", spawn=lambda job: job(),
                     examples_dir=tmp_path / "no-examples", web_dir=dist)
    return TestClient(app, base_url=base_url)


def test_the_built_page_is_served_at_the_root(tmp_path):
    reply = web_client(tmp_path).get("/")
    assert reply.status_code == 200 and reply.text == PAGE
    assert reply.headers["content-type"].startswith("text/html")


def test_its_files_are_served_and_nothing_outside_them(tmp_path):
    client = web_client(tmp_path)
    assert client.get("/assets/app-abc123.js").text == "console.log(1)"
    assert client.get("/theme.js").status_code == 200
    for path in ("/assets/missing.js", "/assets/..%2F..%2Fsecret.txt", "/assets/%2E%2E/secret.txt", "/secret.txt", "/index.html.bak"):
        assert client.get(path).status_code == 404, path


def test_without_a_build_the_root_says_how_to_make_one(tmp_path):
    reply = web_client(tmp_path, built=False).get("/")
    assert reply.status_code == 503
    assert "npm run build" in reply.text


def test_an_unknown_api_path_is_not_answered_with_the_page(tmp_path):
    reply = web_client(tmp_path).get("/api/nope")
    assert reply.status_code == 404 and "Idea Grill" not in reply.text


def test_every_reply_tells_the_browser_to_run_only_the_apps_own_scripts(tmp_path):
    client = web_client(tmp_path)
    for path in ("/", "/api/status", "/api/nope"):
        headers = client.get(path).headers
        policy = dict(part.strip().split(" ", 1) for part in headers["content-security-policy"].split(";") if " " in part.strip())
        assert policy["default-src"] == "'self'", path
        assert "unsafe-inline" not in policy.get("script-src", policy["default-src"]), path
        assert policy["frame-ancestors"] == "'none'" and policy["object-src"] == "'none'", path
        assert headers["x-content-type-options"] == "nosniff", path


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1.evil.example", "evil.example:8787"])
def test_a_request_under_another_site_name_is_refused(tmp_path, host):
    client = web_client(tmp_path)
    assert client.get("/api/status", headers={"host": host}).status_code == 400
    assert client.post("/api/runs", json=NEW_RUN, headers={"host": host}).status_code == 400
    assert client.get("/api/runs").json() == []


@pytest.mark.parametrize("host", ["127.0.0.1:8787", "localhost:8787", "localhost", "[::1]:8787"])
def test_this_computers_own_names_are_accepted(tmp_path, host):
    assert web_client(tmp_path).get("/api/status", headers={"host": host}).status_code == 200


def test_a_post_sent_by_another_site_is_refused_and_starts_nothing(tmp_path):
    client = web_client(tmp_path)
    for origin in ("https://evil.example", "http://127.0.0.1.evil.example:8787", "null"):
        assert client.post("/api/runs", json=NEW_RUN, headers={"origin": origin}).status_code == 403, origin
    assert client.get("/api/runs").json() == []
    assert client.post("/api/runs", json=NEW_RUN, headers={"origin": "http://127.0.0.1:5187"}).status_code == 200


def test_a_post_that_is_not_json_is_refused_and_starts_nothing(tmp_path):
    import json

    client = web_client(tmp_path)
    for kind in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x"):
        reply = client.post("/api/runs", content=json.dumps(NEW_RUN), headers={"content-type": kind})
        assert reply.status_code == 415, kind
    assert client.get("/api/runs").json() == []


def test_a_new_version_of_the_page_is_never_mistaken_for_the_old_one(tmp_path):
    """A host can give every file the same date. Two builds of the page are the same length, so only what they say differs."""
    import os

    client = web_client(tmp_path)
    dist = tmp_path / "dist"
    same_date = (1_540_000_000, 1_540_000_000)
    tags = {}
    for name, path in (("index.html", "/"), ("theme.js", "/theme.js")):
        file = dist / name
        first = file.read_text(encoding="utf-8")
        os.utime(file, same_date)
        before = client.get(path)
        file.write_text(first[:-1] + ("X" if first[-1] != "X" else "Y"), encoding="utf-8")
        os.utime(file, same_date)
        after = client.get(path)
        assert before.headers["etag"] != after.headers["etag"], name
        assert after.text != before.text, name
        for reply in (before, after):
            assert "last-modified" not in reply.headers, name
            assert reply.headers["cache-control"] == "no-cache", name
        tags[name] = after.headers["etag"]
    assert all(tag.startswith('"') and tag.endswith('"') for tag in tags.values())


def test_the_page_and_its_first_script_keep_their_types(tmp_path):
    client = web_client(tmp_path)
    assert client.get("/").headers["content-type"].startswith("text/html")
    assert client.get("/theme.js").headers["content-type"].split(";")[0] in ("text/javascript", "application/javascript")
