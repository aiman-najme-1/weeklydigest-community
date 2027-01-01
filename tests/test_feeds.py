"""Exercise the actual feed, HTTP and URL code entirely offline."""

import socket
import ssl
import threading
from io import BytesIO

import pytest

from weeklydigest import feeds
from weeklydigest.feeds import FeedError, fetch_feed, normalize_url, parse_feed

_FEED = "https://news.example/feed.xml?format=rss"
_PUBLIC = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
_RSS = b"""<rss version="2.0"><channel>
    <item>
        <title>Field &amp; Lab</title>
        <link>https://EXAMPLE.org:443/a?utm_source=x&amp;id=2#top</link>
        <description><![CDATA[<p>A <b>new</b> project.</p><script>hidden</script>
            <p>Tom &amp; Jerry</p>]]></description>
        <pubDate>Sat, 03 Jan 2026 01:04:05 +0300</pubDate>
    </item>
    <item>
        <title>Tracking variant</title><link>https://example.org/a?id=2&amp;fbclid=xyz</link>
        <pubDate>Sat, 03 Jan 2026 01:03:05 +0300</pubDate>
    </item>
</channel></rss>"""


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("A test attempted real network I/O")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected)
    monkeypatch.setattr(socket, "socket", unexpected)


def test_rss_normalizes_dates_and_tracking_variants():
    one, two = parse_feed(_RSS, source="Campus")
    assert one["url"] == two["url"]
    assert one == (
        {
            "title": "Field & Lab",
            "url": "https://example.org/a?id=2",
            "published_at": "2026-01-02T22:04:05+00:00",
            "summary": "A new project. Tom & Jerry",
            "source": "Campus",
        }
    )


def test_atom_alternate_links_dates_and_inline_xhtml():
    xml = """<feed xmlns="http://www.w3.org/2005/Atom">
      <entry><title>خبر جديد</title>
        <link rel="self" href="https://feed.example/self"/>
        <link rel="enclosure" href="https://feed.example/photo.jpg"/>
        <link href="https://paper.example/one"/>
        <content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">
          <style>hidden</style><p>Первый</p><p>Второй</p></div></content>
        <published>2026-01-01T22:15:00-03:00</published>
        <updated>2026-01-03T02:15:00Z</updated>
      </entry>
      <entry><title type="html">&lt;b&gt;New&lt;/b&gt;</title>
        <link rel="alternate" href="https://paper.example/two"/>
        <updated>2026-01-03T02:15:00Z</updated>
      </entry>
    </feed>""".encode()
    one, two = parse_feed(xml, source="Campus")
    assert one["title"] == "خبر جديد"
    assert one["url"] == "https://paper.example/one"
    assert one["summary"] == "Первый Второй"
    assert one["published_at"] == "2026-01-02T01:15:00+00:00"
    assert (two["title"], two["published_at"]) == ("New", "2026-01-03T02:15:00+00:00")


def test_skips_bad_entries_and_accepts_explicit_permalink_with_dc_date():
    xml = b"""<rss xmlns:dc="http://purl.org/dc/elements/1.1/"
        xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
        <item><title>A</title><link>https://e.test/a</link></item>
        <item><title>B</title><link>https://e.test/b</link><pubDate>broken</pubDate></item>
        <item><title>C</title><link>https://e.test/c</link><pubDate>2026-01-01</pubDate></item>
        <item><title>D</title><link>javascript:x</link><dc:date>2026-01-01T00:00Z</dc:date></item>
        <item><title>E</title><guid isPermaLink="false">https://e.test/e</guid>
            <dc:date>2026-01-01T00:00Z</dc:date></item>
        <item><title>F</title><guid isPermaLink="true">https://e.test/f</guid>
            <dc:date>2026-01-01T00:00Z</dc:date>
            <content:encoded>short summary</content:encoded></item>
    </channel></rss>"""
    (article,) = parse_feed(xml, source="Fixture")
    assert (article["title"], article["summary"]) == ("F", "short summary")


@pytest.mark.parametrize(
    ("xml", "code"),
    [
        (b"<rss>", "invalid_xml"),
        (b"<?xml version='1.0' encoding='bogus'?><rss/>", "invalid_xml"),
        (b"<!DOCTYPE rss SYSTEM 'https://e.test/a'><rss><channel/></rss>", "invalid_xml"),
        (b'<!DOCTYPE rss [<!ENTITY x "x">]><rss>&x;</rss>', "invalid_xml"),
        (b"<html><body/></html>", "unsupported_feed"),
        (b"<a>" * 65 + b"</a>" * 65, "feed_too_large"),
        (b"<rss>" + b"<a/>" * 25000 + b"</rss>", "feed_too_large"),
        (b" " * (feeds._MAX_BYTES + 1), "feed_too_large"),
    ],
    ids=["truncated", "encoding", "external", "entity", "html", "depth", "nodes", "bytes"],
)
def test_xml_refusals(xml, code):
    with pytest.raises(FeedError, match=f"^{code}$"):
        parse_feed(xml, source="Fixture")


def test_record_limit_and_title_summary_bounds(monkeypatch):
    monkeypatch.setattr(feeds, "_MAX_ENTRIES", 1)
    data = _RSS.replace(b"Field &amp; Lab", b"A" * 800).replace(b"project.", b"B" * 9000)
    data = data.replace(b"example.org/a?", b"example.org/other?")
    (article,) = parse_feed(data, source="Fixture")
    assert (len(article["title"]), len(article["summary"])) == (250, 2000)


def test_canonical_urls_preserve_nontracking_query_order_and_duplicates():
    url = "HTTPS://BÜCHER.test.:443/é?x=a%2Bb&%75TM_campaign=y&x=b+c&GCLID=abc&flag#top"
    expected = "https://xn--bcher-kva.test/%C3%A9?x=a%2Bb&x=b+c&flag"
    assert normalize_url(url) == normalize_url(expected) == expected
    assert normalize_url("http://NEWS.Example:80") == "http://news.example/"
    assert normalize_url("https://[2606:4700:4700::1111]") == "https://[2606:4700:4700::1111]/"


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/hosts",
        "javascript:x",
        "//example.test/path",
        "http:abc",
        "https://",
        "https://account:secret@e.test",
        "https://e.test:99999/",
        "https://e.test:0",
        "https://e.test\\@example.org/",
        "https://e.test\r\nHeader:foo",
        "https://127.0.0.1",
        "https://127.1",
        "https://0x7f000001",
        "https://2130706433",
        "https://[::1]",
        "https://[::ffff:127.0.0.1]",
        "https://[fe80::a%25en0]",
        "https://localhost.",
        "https://sub.localhost",
        "https://x.local",
        "https://10.0.0.2",
    ],
)
def test_bad_urls(url):
    with pytest.raises(FeedError, match="^invalid_url$"):
        normalize_url(url)


@pytest.mark.parametrize("url", ["http://e.test", "https://e.test:8443"])
def test_fetch_rejects_non_https_or_other_ports_before_dns(url):
    with pytest.raises(FeedError, match="^https_required$"):
        fetch_feed(url, source="Fixture")


@pytest.mark.parametrize(
    "address",
    [
        "10.1.1.1",
        "100.64.0.1",
        "169.254.169.254",
        "224.1.1.1",
        "127.0.0.1",
        "::1",
        "fc00::a",
        "::ffff:127.0.0.1",
        "2002:7f00:1::1",
        "ff02::1",
    ],
)
def test_mixed_dns_answers_block_the_entire_request(monkeypatch, address):
    family = socket.AF_INET6 if ":" in address else socket.AF_INET
    bad = (family, socket.SOCK_STREAM, 6, "", (address, 443))
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [_PUBLIC, bad])
    with pytest.raises(FeedError, match="^blocked_address$"):
        fetch_feed(_FEED, source="Fixture")


def test_dns_errors_are_redacted(monkeypatch):
    def broken(*args, **kwargs):
        raise socket.gaierror("sensitive source data")

    monkeypatch.setattr(socket, "getaddrinfo", broken)
    with pytest.raises(FeedError, match="^fetch_failed$"):
        fetch_feed(_FEED, source="Fixture")


def test_dns_deadline_has_no_network_continuation(monkeypatch):
    released = threading.Event()

    def stalled(*args, **kwargs):
        released.wait(timeout=2)
        return [_PUBLIC]

    monkeypatch.setattr(socket, "getaddrinfo", stalled)
    monkeypatch.setattr(feeds, "_TIMEOUT", 0.02)
    try:
        with pytest.raises(FeedError, match="^feed_timeout$"):
            fetch_feed(_FEED, source="Fixture")
    finally:
        released.set()


class _Socket:
    """The stdlib HTTP client reads real HTTP bytes from this in-memory socket."""

    def __init__(self, response: bytes):
        self.payload = BytesIO(response)
        self.writes = bytearray()
        self.connected = []
        self.sni = []
        self.resolved = []
        self.interrupted = threading.Event()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def settimeout(self, seconds):
        assert 0 < seconds <= feeds._TIMEOUT

    def connect(self, address):
        self.connected.append(address)

    def sendall(self, data):
        self.writes.extend(data)

    def makefile(self, mode):
        assert mode == "rb"
        return self.payload

    def shutdown(self, how):
        self.interrupted.set()

    def close(self):
        pass


def _transport(monkeypatch, response: bytes) -> _Socket:
    fake = _Socket(response)

    def dns(host, port, **kwargs):
        fake.resolved.append((host, port))
        return [_PUBLIC]

    def handshake(context, raw, *, server_hostname):
        assert raw is fake
        assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
        fake.sni.append(server_hostname)
        return fake

    monkeypatch.setattr(socket, "getaddrinfo", dns)
    monkeypatch.setattr(socket, "socket", lambda *args: fake)
    monkeypatch.setattr(ssl.SSLContext, "load_default_certs", lambda self: None)
    monkeypatch.setattr(ssl.SSLContext, "wrap_socket", handshake)
    return fake


def test_http_uses_pinned_address_and_original_hostname_without_proxy(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://localhost:1234")
    fake = _transport(monkeypatch, b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n" + _RSS)
    assert fetch_feed(_FEED, source="Fixture") == parse_feed(_RSS, source="Fixture")
    assert fake.resolved == [("news.example", 443)]
    assert fake.connected == [("8.8.8.8", 443)]
    assert fake.sni == ["news.example"]
    assert fake.writes.startswith(b"GET /feed.xml?format=rss HTTP/1.1\r\n")
    assert b"Host: news.example\r\n" in fake.writes
    assert b"Authorization:" not in fake.writes


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (b"302 Found\r\nLocation: https://other.example/", "http_status"),
        (b"404 Not Found", "http_status"),
        (b"200 OK\r\nContent-Encoding: gzip", "unsupported_encoding"),
        (b"200 OK\r\nContent-Length: 3000000", "feed_too_large"),
        (b"200 OK\r\nContent-Length: 100", "invalid_response"),
        (b"200 OK\r\nContent-Length: -1", "invalid_response"),
        (b"200 OK\r\nContent-Length: 1\r\nContent-Length: 2", "invalid_response"),
    ],
)
def test_bad_http_responses_are_never_followed_or_retried(monkeypatch, response, error):
    fake = _transport(monkeypatch, b"HTTP/1.1 " + response + b"\r\n\r\nbody")
    with pytest.raises(FeedError, match=f"^{error}$"):
        fetch_feed(_FEED, source="Fixture")
    assert len(fake.resolved) == len(fake.connected) == 1
    assert fake.writes.count(b"GET ") == 1


def test_chunked_body_enforces_real_byte_limit(monkeypatch):
    monkeypatch.setattr(feeds, "_MAX_BYTES", 8)
    _transport(
        monkeypatch,
        b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
        b"5\r\n12345\r\n5\r\n67890\r\n0\r\n\r\n",
    )
    with pytest.raises(FeedError, match="^feed_too_large$"):
        fetch_feed(_FEED, source="Fixture")


def test_deadline_interrupts_slow_body_and_discards_late_result(monkeypatch):
    fake = _transport(monkeypatch, b"")

    class SlowResponse(BytesIO):
        def read(self, *args):
            assert fake.interrupted.wait(timeout=2)
            return super().read(*args)

    fake.payload = SlowResponse(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n" + _RSS)
    monkeypatch.setattr(feeds, "_TIMEOUT", 0.1)
    with pytest.raises(FeedError, match="^feed_timeout$"):
        fetch_feed(_FEED, source="Fixture")
    assert fake.interrupted.is_set()


def test_future_copy_cannot_replace_in_window_entry_before_digest_filtering():
    data = _RSS.replace(b"2026 01:03:05", b"2099 01:03:05")
    current, future = parse_feed(data, source="Fixture")
    assert current["url"] == future["url"]
    assert current["published_at"].startswith("2026-")
    assert future["published_at"].startswith("2099-")


def test_rejects_oversized_xml_namespace_before_expansion():
    data = b'<rss xmlns:r="https://' + b"a" * 513 + b'"><channel><r:x/></channel></rss>'
    with pytest.raises(FeedError, match="^feed_too_large$"):
        parse_feed(data, source="Fixture")
