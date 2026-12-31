"""Small, read-only Crossref adapter for public literature metadata.

The adapter intentionally uses Crossref's anonymous REST API directly. It
does not read credentials or local configuration, and it performs one request
at a time so a scheduled research run stays within the public API limits.
"""

from __future__ import annotations

import html
import json
import re
import threading
import time
from datetime import date, datetime
from html.parser import HTMLParser
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import Request, urlopen

API = "https://api.crossref.org/works"
_USER_AGENT = "Idea-Auto-Collector/0.1 (+https://github.com/Vuiora/idea-auto-collector)"
_DOI = re.compile(r"10\.[0-9]{4,9}/[^\s\\\x00-\x1f\x7f-\x9f\ud800-\udfff]+")
_GITHUB_FILTER = re.compile(
    r"""(?<![\w-])-?[a-zA-Z][\w-]*:\s*(?:"[^"]*"|'[^']*'|[^\s，、；;]*)"""
)
_TOKEN = re.compile(r"[a-z0-9]+(?:\+{1,2}|#)?|[\u3400-\u9fff]+")
_ALLOWED_TYPES = ("journal-article", "proceedings-article", "posted-content")
_LOCK = threading.Lock()
_NEXT_REQUEST = {"search": 0.0, "lookup": 0.0}
_MAX_BYTES = 4 * 1024 * 1024
_SELECT = ",".join(
    (
        "DOI",
        "title",
        "author",
        "container-title",
        "abstract",
        "type",
        "published",
        "published-print",
        "published-online",
        "posted",
        "issued",
        "deposited",
        "is-referenced-by-count",
        "references-count",
        "reference",
    )
)


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self.hidden = True
        if tag.split(":")[-1] in ("title", "p", "br", "div", "sec", "li"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.hidden = False

    def handle_data(self, data: str):
        if not self.hidden:
            self.parts.append(data)


class CrossrefUnavailable(RuntimeError):
    """Crossref could not complete a public API request."""


def _plain(value, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    parser = _Text()
    # Some publishers entity-escape the JATS markup itself.
    value = html.unescape(value) if "&lt;" in value else value
    try:
        parser.feed(value)
        parser.close()
        text = "".join(parser.parts)
    except (ValueError, AssertionError):
        text = html.unescape(re.sub(r"<[^>]*>", " ", value))
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", " ", text)
    return " ".join(text.split())[:limit].strip()


def _first(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list) and value and isinstance(value[0], str):
        return value[0]
    return ""


def normalize_doi(doi: str) -> str:
    """Normalize a DOI name and reject URLs with hidden query data."""

    if not isinstance(doi, str) or re.search(r"[\x00-\x1f]", doi):
        raise ValueError("DOI 格式无效")
    value = doi.strip()
    if not value or len(value) > 2048:
        raise ValueError("DOI 格式无效")
    if value.lower().startswith(("doi.org/", "dx.doi.org/")):
        value = "https://" + value
    if value.lower().startswith(("https://", "http://")):
        try:
            parsed = urlsplit(value)
            if (
                parsed.netloc.lower() not in {"doi.org", "dx.doi.org", "www.doi.org"}
                or parsed.query
                or parsed.fragment
                or re.search(r"%(?![a-fA-F0-9]{2})", parsed.path)
            ):
                raise ValueError
            value = unquote(parsed.path.removeprefix("/"), errors="strict")
        except ValueError:
            raise ValueError("DOI 格式无效") from None
    elif value.lower().startswith("doi:"):
        value = value[4:].strip()
    # Legacy suffixes can end in punctuation (including parentheses). Never
    # modify the suffix or let a resolver interpret a dot segment as traversal.
    if not _DOI.fullmatch(value) or any(p in ("", ".", "..") for p in value.split("/")):
        raise ValueError("DOI 格式无效")
    return value.lower()


def doi_url(doi: str) -> str:
    """Return a canonical HTTPS DOI URL with unsafe path characters escaped."""

    normalized = normalize_doi(doi)
    return "https://doi.org/" + quote(normalized, safe="/:;(),._-~")


def _search_terms(query: str) -> str:
    if not isinstance(query, str) or re.search(r"[\x00\ud800-\udfff]", query):
        raise ValueError("检索关键词格式无效")
    value = " ".join(query.split())
    if len(value) > 240:
        raise ValueError("检索关键词应为 1 至 240 个字符")
    if re.search(
        r"(?i)(?:https?://|file:|\\|(?:api[_-]?key|token|password)\s*[:=])", value
    ):
        raise ValueError("检索关键词只能包含公开主题词")
    # Check privacy before removing GitHub qualifiers. Otherwise e.g.
    # "confidential-topic is:private" would send the topic to Crossref.
    if re.search(
        r"""(?i)(?:is|visibility)\s*:\s*["']?(?:private|internal)|"""
        r"""-(?:is|visibility)\s*:\s*["']?public""",
        value,
    ):
        raise RuntimeError("只支持公开文献检索关键词")
    # Strip qualifiers before tokenizing, including quoted values with spaces.
    value = _GITHUB_FILTER.sub(" ", value)
    parts: list[str] = []
    for token in re.split(r"[\s,，、;；|]+", value):
        token = token.strip("\"'`()[]{}")
        if ":" in token or token.startswith(("-", "@")):
            continue
        if "/" in token:
            if not re.fullmatch(r"[\w.-]+/[\w.-]+/?", token):
                continue
            token = re.sub(r"[-_.]+", " ", token.split("/")[1].removesuffix(".git"))
        if re.search(r"\w", token):
            parts.append(token)
    return " ".join(" ".join(parts).split())


def _date_text(value) -> str | None:
    if not isinstance(value, dict):
        return None
    parts = value.get("date-parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], list):
        return None
    parts = parts[0]
    if not 1 <= len(parts) <= 3 or any(type(part) is not int for part in parts):
        return None
    try:
        checked = date(*(parts + [1] * (3 - len(parts))))
    except (OverflowError, ValueError):
        return None
    if checked > date.today():
        return None
    # Partial dates are usable for publication, never turn them into fake days.
    return checked.isoformat()[: (4, 7, 10)[len(parts) - 1]]


def _published(item) -> str | None:
    # The primary date wins conflicts. A compatible field can fill in missing
    # precision without confusing online and print publication dates.
    best = None
    for key in ("published", "published-online", "published-print", "posted", "issued"):
        result = _date_text(item.get(key))
        if result and (best is None or result.startswith(best)):
            best = result
    return best


def _deposited(value) -> str | None:
    day = _date_text(value)
    if day and len(day) == 10:
        return day
    stamp = value.get("date-time") if isinstance(value, dict) else None
    if isinstance(stamp, str):
        try:
            observed = datetime.fromisoformat(stamp.replace("Z", "+00:00")).date()
        except ValueError:
            return None
        if observed <= date.today():
            return observed.isoformat()
    return None


def _tokens(text: str) -> set[str]:
    tokens = set()
    for word in _TOKEN.findall(text.casefold()):
        if "\u3400" <= word[0] <= "\u9fff" and len(word) > 1:
            tokens.update(word[i : i + 2] for i in range(len(word) - 1))
        elif word not in {"the", "a", "of", "for", "and", "or", "in", "with", "to"}:
            tokens.add(word.removesuffix("s") if len(word) > 4 else word)
    return tokens


def _paper(item: dict) -> dict | None:
    if not isinstance(item, dict):
        return None
    try:
        doi = normalize_doi(item.get("DOI", ""))
    except ValueError:
        return None
    title = _plain(_first(item.get("title")), 500)
    paper_type = item.get("type")
    if not title or not isinstance(paper_type, str) or paper_type not in _ALLOWED_TYPES:
        return None
    published = _published(item)
    if not published:
        return None
    authors = []
    raw_authors = item.get("author")
    for author in raw_authors if isinstance(raw_authors, list) else []:
        if not isinstance(author, dict):
            continue
        name = _plain(author.get("name"), 200)
        if not name:
            name = " ".join(
                value
                for value in (
                    _plain(author.get("given"), 100),
                    _plain(author.get("family"), 100),
                )
                if value
            )
        if name:
            authors.append(name)
    venue = _plain(_first(item.get("container-title")), 300)
    if not venue and isinstance(item.get("event"), dict):
        venue = _plain(item["event"].get("name"), 300)
    citations = item.get("is-referenced-by-count")
    if type(citations) is not int or not 0 <= citations < 2**63:
        citations = None
    paper = {
        "doi": doi,
        "title": title,
        "authors": ", ".join(authors)[:1000],
        "venue": venue,
        "abstract": _plain(item.get("abstract"), 2000),
        "type": paper_type,
        "published": published,
        "deposited": _deposited(item.get("deposited")),
        "citations": citations,
        "url": doi_url(doi),
    }
    # A citation count is not a list of edges. Only accept structured DOI
    # evidence; an omitted or unresolvable list must not erase cached links.
    references = item.get("reference")
    if isinstance(references, list):
        unique = set()
        for entry in references:
            if not isinstance(entry, dict) or not entry.get("DOI"):
                continue
            try:
                ref = normalize_doi(entry["DOI"])
            except ValueError:
                continue
            if ref != doi:
                unique.add(ref)
        # The list endpoint calls this select "references-count"; singleton
        # responses can use the singular form instead.
        count = item.get("references-count", item.get("reference-count"))
        if unique or (not references and type(count) is int and count == 0):
            paper["reference_dois"] = sorted(unique)
    return paper


def _get(params: str, *, doi: str | None = None) -> dict:
    endpoint = API
    if doi is not None:
        endpoint += "/" + quote(doi, safe="")
    if params:
        endpoint += "?" + params
    request = Request(
        endpoint,
        headers={"Accept": "application/json", "User-Agent": _USER_AGENT},
    )
    pool = "search" if doi is None else "lookup"
    try:
        # Crossref's public list/singleton pools share one active connection.
        # Space starts in each pool even if a previous request failed.
        with _LOCK:
            delay = _NEXT_REQUEST[pool] - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            _NEXT_REQUEST[pool] = time.monotonic() + (1.05 if doi is None else 0.21)
            with urlopen(request, timeout=15) as response:
                data = response.read(_MAX_BYTES + 1)
        if len(data) > _MAX_BYTES:
            raise ValueError
        result = json.loads(data)
        if not isinstance(result, dict) or result.get("status", "ok") != "ok":
            raise ValueError
        return result
    except HTTPError as exc:
        exc.close()
        if exc.code in (403, 429, 503):
            raise CrossrefUnavailable("Crossref 暂时限流，请稍后重试") from None
        if exc.code == 404:
            raise RuntimeError("Crossref 找不到该 DOI 的公开元数据") from None
        error = CrossrefUnavailable if 500 <= exc.code < 600 else RuntimeError
        raise error(f"Crossref 请求失败（HTTP {exc.code}）") from None
    except (OSError, HTTPException):
        raise CrossrefUnavailable("无法连接 Crossref，请检查网络后重试") from None
    except (ValueError, TypeError, RecursionError):
        raise RuntimeError("Crossref 返回数据格式无效") from None


def search_papers(query: str, limit: int = 3) -> list[dict]:
    """Rank validated, topical Crossref works before truncating the result."""
    from .association import rerank

    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("文献数量应为 1 至 10")
    terms = _search_terms(query)
    wanted = _tokens(terms)
    if not wanted:
        return []
    today = date.today()
    filters = [f"type:{kind}" for kind in _ALLOWED_TYPES]
    filters.append(f"until-pub-date:{today.isoformat()}")
    payload = _get(
        urlencode(
            {
                "query.bibliographic": terms,
                "rows": max(12, limit * 4),
                "filter": ",".join(filters),
                "select": _SELECT,
            }
        )
    )
    message = payload.get("message") if isinstance(payload, dict) else None
    items = message.get("items") if isinstance(message, dict) else None
    if not isinstance(items, list):
        raise RuntimeError("Crossref 返回结果不完整")
    candidates = []
    seen: set[str] = set()
    titles: set[str] = set()
    for index, item in enumerate(items):
        paper = _paper(item)
        if not paper or paper["doi"] in seen:
            continue
        key = re.sub(r"[\W_]+", "", paper["title"].casefold())
        if not key or key in titles:
            continue
        # Crossref also searches journal names. Require topical evidence in the
        # actual title or abstract, using whole words and Chinese bigrams.
        title_hits = wanted & _tokens(paper["title"])
        hits = title_hits | (wanted & _tokens(paper["abstract"]))
        if len(hits) < min(len(wanted), max(2, (len(wanted) + 1) // 2)):
            continue
        titles.add(key)
        seen.add(paper["doi"])
        # Preserve Crossref's relevance order with a small boost to recent work.
        age = today.year - int(paper["published"][:4])
        rank = index + min(8, age) - 2 * len(title_hits)
        candidates.append(((len(hits), -rank, paper["published"]), paper))
    candidates.sort(key=lambda row: row[0], reverse=True)
    return rerank(terms, [paper for _, paper in candidates], papers=True)[:limit]


def refresh_paper(doi: str) -> dict:
    """Refresh one DOI's current public Crossref metadata."""

    normalized = normalize_doi(doi)
    payload = _get("", doi=normalized)
    message = payload.get("message") if isinstance(payload, dict) else None
    paper = _paper(message)
    if not paper:
        raise RuntimeError("Crossref 文献元数据不完整或日期无效")
    if paper["doi"] != normalized:
        raise RuntimeError("Crossref 返回的 DOI 与请求不匹配")
    return paper
