import ipaddress
import socket

import httpx
import pytest

from ideagrill import pages

PUBLIC, PRIVATE = "93.184.216.34", "127.0.0.1"
NAMES = {"good.example": [PUBLIC], "mixed.example": [PUBLIC, PRIVATE], "inside.example": ["10.0.0.7"], "localhost": [PRIVATE]}


def resolve(host, port, **_):
    """Stands in for the name lookup, so no test asks the network. A written address is itself; "localhost" is this computer."""
    try:
        addresses = NAMES.get(host) or [str(ipaddress.ip_address(host))]
    except ValueError:
        raise socket.gaierror(f"unknown name: {host}") from None
    return [(None, None, None, "", (address, port)) for address in addresses]


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:8787/", "http://localhost/", "http://10.0.0.5/", "http://192.168.1.1/", "http://169.254.169.254/latest",
    "http://[::1]/", "http://[::ffff:127.0.0.1]/", "file:///etc/passwd", "ftp://good.example/x", "javascript:alert(1)",
    "http://user:pw@good.example/", "http://good.example:8080/", "https:///nohost", "http://mixed.example/", "http://inside.example/",
    "http://no-such-name.invalid/", "not a url",
])
def test_an_address_that_is_not_a_public_web_page_is_refused(url):
    assert not pages.is_public(url, resolve)


@pytest.mark.parametrize("url", ["https://good.example/page?x=1", f"http://{PUBLIC}/", "https://good.example:443/"])
def test_a_public_web_address_is_allowed(url):
    assert pages.is_public(url, resolve)


def test_page_text_drops_scripts_styles_and_tags():
    raw = "<html><style>p{color:red}</style><script>var secret = 1;</script><p>It asks&nbsp;about your <b>idea</b>.</p></html>"
    text = pages.text_of(raw)
    assert text == "it asks about your idea ."
    assert "secret" not in text and "color" not in text


PAGE = pages.text_of("<p>“Your startup idea does not need a score. It needs a test.” It charges $39 for a report — not more.</p>")


@pytest.mark.parametrize("quote", [
    "Your startup idea does not need a score. It needs a test.",
    '"your startup idea does  not need a SCORE."',
    "It charges $39 for a report - not more.",
    "does not need a score ... It charges $39 for a report",
    "does not need a score … It needs a test",
])
def test_a_quote_is_found_despite_quote_marks_dashes_case_spacing_and_a_cut(quote):
    assert pages.find(PAGE, quote) == "found"


@pytest.mark.parametrize("quote", [
    "Your startup idea needs a score.",
    "does not need a score ... It charges $99 for a report",
])
def test_a_quote_that_is_not_on_the_page_is_missing(quote):
    assert pages.find(PAGE, quote) == "missing"


@pytest.mark.parametrize("quote", ["", "a test", "...", "It ... a ... not"])
def test_a_quote_too_short_to_prove_anything_is_not_checked(quote):
    assert pages.find(PAGE, quote) == "short"


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def html(body, status=200, kind="text/html; charset=utf-8", **headers):
    return httpx.Response(status, content=body.encode(), headers={"content-type": kind, **headers})


def test_a_page_is_read_as_plain_text():
    got = pages.read("https://good.example/a", client(lambda request: html("<p>Free forever.</p>")), resolve)
    assert got == "free forever."


def test_a_redirect_is_followed_to_another_public_page():
    def handler(request):
        if request.url.path == "/old":
            return httpx.Response(301, headers={"location": "/new"})
        return html("<p>Moved here.</p>")
    assert pages.read("https://good.example/old", client(handler), resolve) == "moved here."


@pytest.mark.parametrize("target", ["http://127.0.0.1:8787/api/runs", "http://inside.example/", "file:///etc/passwd"])
def test_a_redirect_to_a_private_address_is_never_followed(target):
    asked = []

    def handler(request):
        asked.append(str(request.url))
        return httpx.Response(302, headers={"location": target})
    assert pages.read("https://good.example/a", client(handler), resolve) is None
    assert asked == ["https://good.example/a"]


def test_a_private_address_is_never_asked():
    asked = []
    assert pages.read("http://127.0.0.1:8787/", client(lambda request: asked.append(1) or html("x")), resolve) is None
    assert asked == []


@pytest.mark.parametrize("reply", [
    html("gone", status=404), html("no", status=403), html("%PDF-1.7", kind="application/pdf"),
    httpx.Response(302, headers={"location": "/again"}),
])
def test_a_page_that_does_not_open_as_text_reads_as_none(reply):
    assert pages.read("https://good.example/a", client(lambda request: reply), resolve) is None


def test_a_failed_connection_reads_as_none():
    def handler(request):
        raise httpx.ConnectTimeout("too slow")
    assert pages.read("https://good.example/a", client(handler), resolve) is None


def test_a_huge_page_is_cut_not_loaded_whole():
    big = "<p>start here.</p>" + "x" * (pages.MAX_BYTES * 2)
    got = pages.read("https://good.example/a", client(lambda request: html(big)), resolve)
    assert got.startswith("start here.") and len(got) <= pages.MAX_BYTES


def test_the_reader_says_what_it_is_and_does_not_pose_as_a_browser():
    assert "IdeaGrill" in pages._AGENT and "Mozilla" not in pages._AGENT
