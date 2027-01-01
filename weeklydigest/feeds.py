"""Bounded feeds for operator-configured sources. Article links are never fetched."""

from __future__ import annotations

import http.client
import re
import socket
import ssl
import threading
import time
from collections.abc import Iterator
from concurrent.futures import Future
from contextlib import suppress
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from ipaddress import IPv4Address, IPv6Address, ip_address
from urllib.parse import quote, unquote_plus, urlsplit, urlunsplit
from xml.etree.ElementTree import Element, ParseError, TreeBuilder

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

_MAX_BYTES = 2 * 1024 * 1024
_MAX_ENTRIES = 500
_TIMEOUT = 10.0
_DNS_SLOTS = threading.BoundedSemaphore(4)
_ATOM = "{http://www.w3.org/2005/Atom}"
_DC_DATE = "{http://purl.org/dc/elements/1.1/}date"
_RSS_CONTENT = "{http://purl.org/rss/1.0/modules/content/}encoded"
_TRACKING = frozenset(
    [
        "fbclid",
        "gclid",
        "dclid",
        "msclkid",
        "twclid",
        "yclid",
        "igshid",
        "mc_cid",
        "mc_eid",
        "gbraid",
        "wbraid",
    ]
)
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_HIDDEN = frozenset({"script", "style", "template", "noscript", "iframe", "object", "svg"})
_BREAKS = frozenset({"br", "p", "div", "li", "tr", "td", "blockquote", "hr"})


class FeedError(Exception):
    """A stable error code safe to display without exposing the request or payload."""


def _public(address: IPv4Address | IPv6Address) -> bool:
    if not address.is_global or address.is_multicast or address.is_reserved:
        return False
    if isinstance(address, IPv6Address):
        # Exclude transition mechanisms that can conceal an IPv4 destination.
        return not (
            address.ipv4_mapped or address.sixtofour or address.teredo or address.is_site_local
        )
    return True


def _authority(host: str) -> str:
    if not host or "%" in host:
        raise FeedError("invalid_url")
    try:
        addr = ip_address(host)
    except ValueError:
        pass
    else:
        if not _public(addr):
            raise FeedError("invalid_url")
        return f"[{addr}]" if addr.version == 6 else str(addr)
    name = host.encode("idna").decode("ascii").lower().removesuffix(".")
    labels = name.split(".")
    if (
        len(name) > 253
        or len(labels) < 2
        or not all(_LABEL.fullmatch(label) for label in labels)
        or labels[-1] in {"localhost", "local", "internal", "onion", "lan"}
        or name.endswith(".home.arpa")
        or re.fullmatch(r"[0-9]+|0x[0-9a-f]+", labels[-1])
    ):
        raise FeedError("invalid_url")
    return name


def normalize_url(url: str) -> str:
    """Canonical HTTP(S) article link. Keep non-tracking parameters in their original order."""
    if (
        not isinstance(url, str)
        or not url
        or len(url) > 4096
        or re.search(r"[\s\\\x00-\x1f\x7f]", url)
    ):
        raise FeedError("invalid_url")
    try:
        parts = urlsplit(url)
        if (
            parts.scheme not in ("http", "https")
            or parts.username is not None
            or parts.netloc.endswith(":")
            or parts.port == 0
        ):
            raise FeedError("invalid_url")
        authority = _authority(parts.hostname or "")
        if parts.port and parts.port != (443 if parts.scheme == "https" else 80):
            authority += f":{parts.port}"
        path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
        params = []
        for field in parts.query.split("&"):
            key = unquote_plus(field.partition("=")[0]).lower()
            if field and not key.startswith("utm_") and key not in _TRACKING:
                params.append(field)
        query = quote("&".join(params), safe="/?%:@!$&'()*+,;=-._~")
        result = urlunsplit((parts.scheme, authority, path, query, ""))
        if len(result) > 4096:
            raise FeedError("invalid_url")
        return result
    except ValueError:
        raise FeedError("invalid_url") from None


class _PlainText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in _HIDDEN:
            self.hidden += 1
        elif tag in _BREAKS:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in _HIDDEN and self.hidden:
            self.hidden -= 1
        elif tag in _BREAKS:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def _xml_text(node: Element) -> Iterator[str]:
    # Atom XHTML may contain actual child elements as well as escaped HTML.
    if node.text:
        yield node.text
    for child in node:
        tag = child.tag.rpartition("}")[2].lower()
        if tag not in _HIDDEN:
            if tag in _BREAKS:
                yield " "
            yield from _xml_text(child)
            if tag in _BREAKS:
                yield " "
        if child.tail:
            yield child.tail


def _plain(node: Element | None, limit: int) -> str:
    if node is None:
        return ""
    parser = _PlainText()
    try:
        parser.feed("".join(_xml_text(node))[:8192])
        parser.close()
    except (AssertionError, ValueError):
        return ""
    text = re.sub(
        r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", "", "".join(parser.parts)
    )
    return " ".join(text.split())[:limit].strip()


def _published(raw: str) -> str | None:
    raw = raw.strip()
    if not raw or len(raw) > 128:
        return None
    try:
        try:
            date = datetime.fromisoformat(raw)
        except ValueError:
            date = parsedate_to_datetime(raw)
        if date.tzinfo is None:
            return None
        return date.astimezone(UTC).isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError, IndexError):
        return None


class _BoundedTree(TreeBuilder):
    """Limit expanded XML during parsing, before an oversized tree can be built."""

    def __init__(self) -> None:
        super().__init__()
        self.depth = self.nodes = 0

    def start_ns(self, prefix: str, uri: str) -> None:
        # A long URI is repeated in every qualified tag and attribute name.
        if len(uri) > 512:
            raise FeedError("feed_too_large")

    def start(self, tag: str, attrs: dict) -> Element:
        self.depth += 1
        self.nodes += 1 + len(attrs)
        if self.depth > 64 or self.nodes > 25000:
            raise FeedError("feed_too_large")
        return super().start(tag, attrs)

    def end(self, tag: str) -> Element:
        self.depth -= 1
        return super().end(tag)


def _entries(data: bytes) -> tuple[Element, str | None]:
    if not isinstance(data, bytes) or len(data) > _MAX_BYTES:
        raise FeedError("feed_too_large")
    try:
        parser = ElementTree.DefusedXMLParser(
            target=_BoundedTree(), forbid_dtd=True, forbid_entities=True, forbid_external=True
        )
        parser.feed(data)
        root = parser.close()
    except (ParseError, DefusedXmlException, LookupError, ValueError):
        raise FeedError("invalid_xml") from None
    if root.tag == "rss":
        channel = root.find("channel")
        if channel is not None:
            return channel, None
    if root.tag in (_ATOM + "feed", "feed"):
        return root, root.tag.removesuffix("feed")
    raise FeedError("unsupported_feed")


def _link(entry: Element, atom: str | None) -> str:
    if atom is None:
        url = entry.findtext("link", "").strip()
        guid = entry.find("guid")
        if not url and guid is not None and guid.get("isPermaLink", "true").lower() == "true":
            url = (guid.text or "").strip()
        return normalize_url(url)
    for link in entry.iterfind(atom + "link"):
        if link.get("rel", "alternate") == "alternate" and link.get("href"):
            return normalize_url(link.get("href", "").strip())
    raise FeedError("invalid_url")


def parse_feed(data: bytes, *, source: str) -> list[dict]:
    """Normalize dated RSS or Atom entries. The digest deduplicates after date filtering."""
    container, atom = _entries(data)
    if atom is None:
        tag, date, fallback, summary, content = (
            "item",
            "pubDate",
            _DC_DATE,
            "description",
            _RSS_CONTENT,
        )
    else:
        tag, date, fallback, summary, content = (
            atom + name for name in ("entry", "published", "updated", "summary", "content")
        )
    articles = []
    for index, entry in enumerate(container.iterfind(tag)):
        if index >= _MAX_ENTRIES:
            break
        published = _published(entry.findtext(date) or entry.findtext(fallback, ""))
        if published is None:
            continue
        try:
            url = _link(entry, atom)
        except FeedError:
            continue
        title = _plain(entry.find((atom or "") + "title"), 250)
        if title:
            articles.append(
                {
                    "title": title,
                    "url": url,
                    "summary": _plain(entry.find(summary), 2000)
                    or _plain(entry.find(content), 2000),
                    "published_at": published,
                    "source": source,
                }
            )
    return articles


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise FeedError("feed_timeout")
    return remaining


def _resolve(host: str, deadline: float) -> tuple[int, tuple]:
    """Bound even a stalled system resolver. A late DNS answer cannot initiate a connection."""
    future: Future = Future()

    def lookup() -> None:
        try:
            future.set_result(socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM))
        except (OSError, ValueError) as exc:
            future.set_exception(exc)
        finally:
            _DNS_SLOTS.release()

    if not _DNS_SLOTS.acquire(blocking=False):
        raise FeedError("resolver_busy")
    try:
        threading.Thread(target=lookup, daemon=True).start()
    except RuntimeError:
        _DNS_SLOTS.release()
        raise FeedError("resolver_busy") from None
    answers = future.result(timeout=_remaining(deadline))
    if not answers:
        raise FeedError("fetch_failed")
    for family, _, _, _, sockaddr in answers:
        if family not in (socket.AF_INET, socket.AF_INET6) or not _public(ip_address(sockaddr[0])):
            raise FeedError("blocked_address")
    family, _, _, _, sockaddr = answers[0]
    return family, sockaddr


def _body(response: http.client.HTTPResponse) -> bytes:
    if response.status != 200:  # Includes redirects. Never follow Location.
        raise FeedError("http_status")
    if response.getheader("Content-Encoding", "identity").lower() != "identity":
        raise FeedError("unsupported_encoding")
    size = response.getheader("Content-Length")
    if size is not None:
        if not re.fullmatch(r"[0-9]{1,16}", size):
            raise FeedError("invalid_response")
        if int(size) > _MAX_BYTES:
            raise FeedError("feed_too_large")
    data = response.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise FeedError("feed_too_large")
    if size is not None and int(size) != len(data):
        raise FeedError("invalid_response")
    return data


def _download(host: str, target: str) -> bytes:
    deadline = time.monotonic() + _TIMEOUT
    family, sockaddr = _resolve(host, deadline)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    # Dial one validated numeric address. TLS and HTTP still use the original hostname.
    with socket.socket(family, socket.SOCK_STREAM) as raw:
        raw.settimeout(_remaining(deadline))
        raw.connect(sockaddr)
        raw.settimeout(_remaining(deadline))
        with context.wrap_socket(raw, server_hostname=host) as tls:
            connection = http.client.HTTPSConnection(host, context=context)
            connection.auto_open = False
            connection.sock = tls

            def interrupt() -> None:
                # A read timeout alone cannot bound a peer trickling response headers.
                with suppress(OSError):
                    tls.shutdown(socket.SHUT_RDWR)

            timer = threading.Timer(_remaining(deadline), interrupt)
            timer.daemon = True
            timer.start()
            try:
                connection.request(
                    "GET",
                    target,
                    headers={
                        "User-Agent": "WeeklyDigest-Community/1",
                        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
                        "Accept-Encoding": "identity",
                        "Connection": "close",
                    },
                )
                with connection.getresponse() as response:
                    data = _body(response)
            finally:
                timer.cancel()
                connection.close()
    _remaining(deadline)
    return data


def fetch_feed(url: str, *, source: str) -> list[dict]:
    """Read one operator-configured public HTTPS source, directly, without retries or proxies."""
    parts = urlsplit(normalize_url(url))
    if parts.scheme != "https" or parts.port is not None:
        raise FeedError("https_required")
    target = parts.path + ("?" + parts.query if parts.query else "")
    try:
        data = _download(parts.hostname or "", target)
    except TimeoutError:
        raise FeedError("feed_timeout") from None
    except (OSError, ValueError, http.client.HTTPException):
        raise FeedError("fetch_failed") from None
    return parse_feed(data, source=source)
