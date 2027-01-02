"""Local evidence and ideas shared by the web UI and the daily collector."""

from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit

from . import keywords, search_rules
from .config import CATEGORIES, TOPICS, title_key
from .literature import doi_url, normalize_doi
from .paths import DATABASE, PACKAGE

STAGES = ("待评估", "调研中", "验证中", "已采纳")
LOCAL_ORIGINS = ("对话采集", "知识库")
CONVERSATION_PROVIDERS = ("codex", "claude", "antigravity", "json", "jsonl")
CONVERSATION_CANDIDATE_STATUSES = ("new", "accepted", "dismissed", "merged")
SCHEMA = """
CREATE TABLE IF NOT EXISTS ideas(
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, title_key TEXT UNIQUE NOT NULL,
    detail TEXT NOT NULL, category TEXT NOT NULL, query TEXT NOT NULL,
    origin TEXT NOT NULL, created TEXT NOT NULL, source_url TEXT, source_date TEXT,
    searched TEXT, error TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS source_once ON ideas(source_url) WHERE origin='AI';
CREATE TABLE IF NOT EXISTS projects(
    full_name TEXT COLLATE NOCASE PRIMARY KEY, url TEXT NOT NULL,
    description TEXT, stars INTEGER, language TEXT, pushed_at TEXT, archived INTEGER,
    checked TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_networks(
    full_name TEXT COLLATE NOCASE PRIMARY KEY REFERENCES projects(full_name) ON DELETE CASCADE,
    snapshot TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS matches(
    idea_id INTEGER REFERENCES ideas(id),
    full_name TEXT COLLATE NOCASE REFERENCES projects(full_name),
    PRIMARY KEY(idea_id,full_name)
);
CREATE TABLE IF NOT EXISTS events(
    full_name TEXT COLLATE NOCASE REFERENCES projects(full_name),
    at TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, url TEXT NOT NULL,
    PRIMARY KEY(full_name,at,url)
);
CREATE TABLE IF NOT EXISTS runs(
    id INTEGER PRIMARY KEY, label TEXT NOT NULL, idea_id INTEGER,
    started TEXT NOT NULL, finished TEXT, summary TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS knowledge_sources(
    id INTEGER PRIMARY KEY AUTOINCREMENT, root TEXT NOT NULL UNIQUE,
    provider TEXT NOT NULL, tag TEXT NOT NULL, auto_import INTEGER NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1, last_scan TEXT, error TEXT, skipped INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS knowledge_notes(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL REFERENCES knowledge_sources(id) ON DELETE CASCADE,
    path TEXT NOT NULL, uid TEXT NOT NULL, digest TEXT NOT NULL, modified TEXT NOT NULL,
    title TEXT NOT NULL, detail TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'present',
    idea_id INTEGER REFERENCES ideas(id) ON DELETE SET NULL,
    managed INTEGER NOT NULL DEFAULT 0, ignored INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS notes_by_source ON knowledge_notes(source_id);
CREATE INDEX IF NOT EXISTS notes_by_idea ON knowledge_notes(idea_id);
CREATE TABLE IF NOT EXISTS idea_activity(
    id INTEGER PRIMARY KEY, idea_id INTEGER NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
    note_id INTEGER REFERENCES knowledge_notes(id) ON DELETE CASCADE,
    at TEXT NOT NULL, kind TEXT NOT NULL, previous TEXT, current TEXT
);
CREATE INDEX IF NOT EXISTS activity_by_idea ON idea_activity(idea_id,id);
CREATE TABLE IF NOT EXISTS deployment_batches(
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, created TEXT NOT NULL,
    approved TEXT, started TEXT, finished TEXT, status TEXT NOT NULL,
    plan TEXT NOT NULL, summary TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS deployment_items(
    id INTEGER PRIMARY KEY, batch_id INTEGER NOT NULL REFERENCES deployment_batches(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL, sha TEXT NOT NULL, profile TEXT NOT NULL,
    status TEXT NOT NULL, detail TEXT, started TEXT, finished TEXT,
    UNIQUE(batch_id, full_name)
);
CREATE TABLE IF NOT EXISTS conversation_sources(
    id INTEGER PRIMARY KEY AUTOINCREMENT, provider TEXT NOT NULL, root TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1, consented_at TEXT,
    config_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(provider, root)
);
CREATE TABLE IF NOT EXISTS conversation_cursors(
    source_id INTEGER NOT NULL REFERENCES conversation_sources(id) ON DELETE CASCADE,
    locator_hash TEXT NOT NULL, cursor_json TEXT NOT NULL,
    parser_version TEXT NOT NULL DEFAULT '1', last_seen_at TEXT NOT NULL,
    last_error TEXT,
    PRIMARY KEY(source_id, locator_hash)
);
CREATE TABLE IF NOT EXISTS conversation_candidates(
    id INTEGER PRIMARY KEY AUTOINCREMENT, canonical_hash TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL, detail TEXT NOT NULL, category TEXT NOT NULL,
    query TEXT NOT NULL, score REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'new', idea_id INTEGER REFERENCES ideas(id),
    created TEXT NOT NULL, updated TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS conversation_pending
    ON conversation_candidates(status,updated DESC,id DESC);
CREATE TABLE IF NOT EXISTS conversation_evidence(
    candidate_id INTEGER NOT NULL REFERENCES conversation_candidates(id) ON DELETE CASCADE,
    source_id INTEGER NOT NULL REFERENCES conversation_sources(id) ON DELETE CASCADE,
    conversation_id TEXT NOT NULL, message_id TEXT NOT NULL,
    message_hash TEXT NOT NULL, redacted_excerpt TEXT NOT NULL,
    observed_at TEXT NOT NULL, locator_hash TEXT NOT NULL,
    PRIMARY KEY(candidate_id, source_id, conversation_id, message_id, message_hash)
);
CREATE INDEX IF NOT EXISTS conversation_evidence_message
    ON conversation_evidence(conversation_id,message_id);
CREATE INDEX IF NOT EXISTS conversation_evidence_source
    ON conversation_evidence(source_id);
CREATE TABLE IF NOT EXISTS papers(
    doi TEXT COLLATE NOCASE PRIMARY KEY NOT NULL, url TEXT NOT NULL,
    title TEXT NOT NULL, authors TEXT NOT NULL, venue TEXT NOT NULL,
    abstract TEXT NOT NULL, type TEXT NOT NULL, published TEXT NOT NULL,
    deposited TEXT, citations INTEGER CHECK(citations>=0), checked_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS paper_matches(
    idea_id INTEGER NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
    doi TEXT COLLATE NOCASE NOT NULL REFERENCES papers(doi) ON DELETE CASCADE,
    PRIMARY KEY(idea_id,doi)
);
CREATE TABLE IF NOT EXISTS paper_events(
    doi TEXT COLLATE NOCASE NOT NULL REFERENCES papers(doi) ON DELETE CASCADE,
    at TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, url TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS paper_history ON paper_events(doi,at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS paper_event_once
    ON paper_events(doi,at,kind,text,url);
CREATE TABLE IF NOT EXISTS paper_references(
    doi TEXT COLLATE NOCASE NOT NULL REFERENCES papers(doi) ON DELETE CASCADE,
    cited_doi TEXT COLLATE NOCASE NOT NULL,
    PRIMARY KEY(doi,cited_doi)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS project_similarities(
    idea_id INTEGER NOT NULL, full_name TEXT COLLATE NOCASE NOT NULL,
    score REAL NOT NULL CHECK(score BETWEEN -1 AND 1),
    basis TEXT NOT NULL CHECK(basis='repository'),
    PRIMARY KEY(idea_id,full_name),
    FOREIGN KEY(idea_id,full_name) REFERENCES matches(idea_id,full_name) ON DELETE CASCADE
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS paper_similarities(
    idea_id INTEGER NOT NULL, doi TEXT COLLATE NOCASE NOT NULL,
    score REAL NOT NULL CHECK(score BETWEEN -1 AND 1),
    basis TEXT NOT NULL CHECK(basis IN ('title','abstract')),
    PRIMARY KEY(idea_id,doi),
    FOREIGN KEY(idea_id,doi) REFERENCES paper_matches(idea_id,doi) ON DELETE CASCADE
) WITHOUT ROWID;
"""


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _field(item, key, limit):
    value = item.get(key, "")
    if not isinstance(value, str) or len(value.strip()) > limit or re.search(r"[\0\ud800-\udfff]", value):
        raise ValueError(f"{key} 格式无效或超过 {limit} 字")
    return value.strip()


def suggest_keywords(item):
    if not item or set(item) - {"title", "detail"}:
        raise ValueError("请求字段无效")
    return keywords.suggest(_field(item, "title", 60), _field(item, "detail", 500))


def _check_query(query):
    # Reject invalid edits before opening a run or clearing any existing scores.
    try:
        rules = search_rules.parse(query)
    except RuntimeError as exc:
        raise ValueError(str(exc)) from None
    if not rules.groups and not rules.filters:
        raise ValueError("请填写检索关键词")


def checked_idea(item, origin):
    if not isinstance(item, dict):
        raise ValueError("需要灵感对象")
    title = _field(item, "title", 60)
    key = title_key(title)
    if not key:
        raise ValueError("请填写灵感名称")
    category = _field(item, "category", 20) or "其他"
    if category not in CATEGORIES:
        raise ValueError("请选择已有研究方向")
    source = day = None
    if origin not in ("手动", *LOCAL_ORIGINS):
        source = _field(item, "source_url", 2048)
        url = urlsplit(source)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username is not None
            or re.search(r"[\s\\]", source)
        ):
            raise ValueError("缺少有效的 HTTPS 来源")
        if origin == "AI":
            day = _field(item, "source_date", 10)
            published = date.fromisoformat(day)
            if (
                published.isoformat() != day
                or not 0 <= (date.today() - published).days < 14
            ):
                raise ValueError("只接收最近 14 天内的公开进展")
        else:
            day = next(e["at"] for e in item["project"]["events"] if e["url"] == source)
    detail = _field(item, "detail", 500)
    query = ""
    if origin not in LOCAL_ORIGINS:
        query = _field(item, "query", 100)
        if not query and origin == "手动":
            query = keywords.suggest(title, detail)["query"]
        query = query or title
        _check_query(query)
    return (
        title,
        key,
        detail,
        category,
        query,
        origin,
        now(),
        source,
        day,
    )


def _add(db, item, origin):
    cur = db.execute(
        """INSERT INTO ideas(title,title_key,detail,category,query,origin,created,
           source_url,source_date) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING""",
        checked_idea(item, origin),
    )
    if cur.rowcount:
        return cur.lastrowid
    if origin == "手动":
        raise ValueError("已收录同名灵感，可在灵感库中重新检索")
    return None


def _index_project_source(db, idea_id, source_url):
    """Keep the evidence URL intact and index the exact GitHub owner/repo."""
    from .github import _repo_name

    try:
        url = urlsplit(source_url or "")
    except ValueError:
        return
    if url.scheme != "https" or url.netloc.lower() != "github.com":
        return
    name = _repo_name("/".join(url.path.split("/")[1:3]))
    if not name:
        return
    db.execute("UPDATE ideas SET source_project=? WHERE id=?", (name, idea_id))
    db.execute(
        """INSERT OR IGNORE INTO matches(idea_id,full_name)
           SELECT ?,full_name FROM projects WHERE full_name=?""",
        (idea_id, name),
    )


def _project(db, p, idea_id=None):
    name = p["full_name"]
    db.execute(
        """INSERT INTO projects(full_name,url,description,stars,language,pushed_at,
           archived,checked) VALUES(?,?,?,?,?,?,?,?)
           ON CONFLICT(full_name) DO UPDATE SET
           stars=excluded.stars, pushed_at=excluded.pushed_at, archived=excluded.archived,
           description=coalesce(nullif(trim(excluded.description),''),projects.description),
           language=excluded.language, checked=excluded.checked""",
        (
            name,
            p["url"],
            p["description"],
            p["stars"],
            p["language"],
            p["pushed_at"],
            int(p["archived"]),
            now(),
        ),
    )
    # The NOCASE upsert preserves the original spelling. Event URLs and
    # pinned commit prefixes must use it too, without folding release tags.
    name = db.execute(
        "SELECT full_name FROM projects WHERE full_name=?", (name,)
    ).fetchone()[0]
    root = f"https://github.com/{name}"
    if idea_id:
        db.execute("INSERT OR IGNORE INTO matches VALUES(?,?)", (idea_id, name))
    # The source idea can arrive before this repository is found by another search.
    db.execute(
        """INSERT OR IGNORE INTO matches(idea_id,full_name)
           SELECT id,? FROM ideas WHERE source_project=?""",
        (name, name),
    )
    events = list(p.get("events", ()))
    if p.get("release"):
        events.append(p["release"])
    if p.get("activity_at"):
        events.append(
            dict(at=p["activity_at"], text=p["activity"], url=p["activity_url"])
        )
    for event in events:
        url = event["url"]
        prefix, suffix = url[: len(root)], url[len(root) :]
        if prefix.lower() == root.lower() and (not suffix or suffix[0] in "/?#"):
            url = root + suffix
        kind = (
            "release"
            if "/releases/" in url or "/tags/" in url
            else "commit"
            if "/commit/" in url
            else "push"
        )
        day = date.fromisoformat(event["at"][:10]).isoformat()
        db.execute(
            "INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)",
            (name, day, kind, event["text"][:300], url),
        )


def _save_similarity(db, kind, idea_id, identifier, value):
    """Keep the last successful score per idea and result, independently of syncs."""
    if value is None:
        return
    allowed = ("repository",) if kind == "project" else ("title", "abstract")
    if not isinstance(value, dict) or value.get("basis") not in allowed:
        raise ValueError("关联评分格式无效")
    score = value.get("score")
    if type(score) not in (int, float) or not -1 <= score <= 1:
        raise ValueError("关联评分格式无效")
    db.execute(
        f"INSERT OR REPLACE INTO {kind}_similarities VALUES(?,?,?,?)",
        (idea_id, identifier, score, value["basis"]),
    )


def _attach_match(item, row):
    item["ideas"].append(row["idea_id"])
    if row["score"] is not None:
        item.setdefault("similarities", {})[str(row["idea_id"])] = {
            "score": row["score"],
            "basis": row["basis"],
        }


def _current_search(db, idea_id, query):
    """A scheduled sync may finish after a manual change of search terms."""
    return query is None or db.execute(
        "SELECT 1 FROM ideas WHERE id=? AND query=?", (idea_id, query)
    ).fetchone() is not None


def _paper_date(value):
    """Validate the calendar date without inventing a month or day in storage."""
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}(?:-[0-9]{2}){0,2}", value
    ):
        raise ValueError("文献日期无效")
    try:
        date.fromisoformat(value + {4: "-01-01", 7: "-01", 10: ""}[len(value)])
    except ValueError:
        raise ValueError("文献日期无效") from None
    return value


def _index_paper_source(db, idea_id, source_url):
    """Retain the exact source URL but index resolver aliases by DOI."""
    try:
        doi = normalize_doi(source_url)
    except ValueError:
        return
    db.execute("UPDATE ideas SET source_doi=? WHERE id=?", (doi, idea_id))
    db.execute(
        """INSERT OR IGNORE INTO paper_matches(idea_id,doi)
           SELECT ?,doi FROM papers WHERE doi=?""",
        (idea_id, doi),
    )


def _paper_text(paper, key, limit):
    value = paper.get(key)
    if value is None:
        return ""
    if not isinstance(value, str) or "\0" in value:
        raise ValueError("文献字段格式无效")
    text = re.sub(r"</?[a-zA-Z][^<>]*>", " ", unescape(value))
    return " ".join(text.split())[:limit]


def _paper(db, paper, checked_at):
    """Save one public record under a write lock shared with its event history."""
    if not isinstance(paper, dict):
        raise ValueError("需要文献对象")
    doi = normalize_doi(paper.get("doi"))
    url = doi_url(doi)
    title = _paper_text(paper, "title", 1000)
    if not title:
        raise ValueError("文献标题不能为空")
    published = _paper_date(paper.get("published"))
    deposited = paper.get("deposited")
    if deposited is not None:
        deposited = _paper_date(deposited)
    citations = paper.get("citations")
    if citations is not None and (
        type(citations) is not int or not 0 <= citations < 2**63
    ):
        raise ValueError("文献引用次数无效")
    old = db.execute(
        "SELECT published,deposited,citations FROM papers WHERE doi=?", (doi,)
    ).fetchone()
    # A cached search may arrive after a more recent DOI refresh. Record the
    # check and its idea match without reverting the paper or its history.
    if old and deposited and old["deposited"] and deposited < old["deposited"]:
        db.execute("UPDATE papers SET checked_at=? WHERE doi=?", (checked_at, doi))
        return doi
    # Retain finer precision only when the reported year or month still agrees.
    if old and old["published"].startswith(published + "-"):
        published = old["published"]
    db.execute(
        """INSERT INTO papers(doi,url,title,authors,venue,abstract,type,published,
           deposited,citations,checked_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(doi) DO UPDATE SET
           url=excluded.url, title=excluded.title,
           authors=coalesce(nullif(excluded.authors,''),papers.authors),
           venue=coalesce(nullif(excluded.venue,''),papers.venue),
           abstract=coalesce(nullif(excluded.abstract,''),papers.abstract),
           type=coalesce(nullif(excluded.type,''),papers.type),
           published=excluded.published,
           deposited=coalesce(excluded.deposited,papers.deposited),
           citations=coalesce(excluded.citations,papers.citations),
           checked_at=excluded.checked_at""",
        (
            doi,
            url,
            title,
            _paper_text(paper, "authors", 1000),
            _paper_text(paper, "venue", 500),
            _paper_text(paper, "abstract", 5000),
            _paper_text(paper, "type", 80),
            published,
            deposited,
            citations,
            checked_at,
        ),
    )

    # Targets need not be in the library: two papers can cite the same
    # external work. Replace a snapshot atomically with its parent record.
    if "reference_dois" in paper:
        if not isinstance(paper["reference_dois"], list):
            raise ValueError("文献参考 DOI 列表无效")
        refs = {normalize_doi(ref) for ref in paper["reference_dois"]}
        refs.discard(doi)
        db.execute("DELETE FROM paper_references WHERE doi=?", (doi,))
        db.executemany(
            "INSERT INTO paper_references(doi,cited_doi) VALUES(?,?)",
            ((doi, ref) for ref in refs),
        )

    def event(at, kind, text):
        # A count can oscillate within one day. Keep the most recent occurrence
        # of each distinct change first when ordering that day's events by rowid.
        db.execute(
            "INSERT OR REPLACE INTO paper_events(doi,at,kind,text,url) VALUES(?,?,?,?,?)",
            (doi, at, kind, text, url),
        )

    if not old:
        event(published, "published", "文献发表")
        # The DOI can first appear in a different idea's search. Existing
        # papers are already linked when their source ideas are imported.
        db.execute(
            """INSERT OR IGNORE INTO paper_matches(idea_id,doi)
               SELECT id,? FROM ideas WHERE source_doi=?""",
            (doi, doi),
        )
    elif published != old["published"]:
        db.execute(
            "UPDATE paper_events SET at=? WHERE doi=? AND kind='published'",
            (published, doi),
        )
    if (
        old
        and old["deposited"]
        and deposited
        and deposited.startswith(old["deposited"] + "-")
    ):
        db.execute(
            "UPDATE paper_events SET at=? WHERE doi=? AND kind='metadata' AND at=?",
            (deposited, doi, old["deposited"]),
        )
    elif deposited and (not old or deposited != old["deposited"]):
        event(deposited, "metadata", "Crossref 元数据记录更新")
    if old and citations is not None and old["citations"] is not None:
        if citations != old["citations"]:
            event(
                checked_at[:10],
                "citations",
                f"Crossref 引用次数变化：{old['citations']} → {citations}",
            )
    return doi


class Radar:
    def __init__(self, path=DATABASE, seed=True):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)
            # The dashboard and daily collector may upgrade the same database at once.
            db.execute("BEGIN IMMEDIATE")
            if "idea_id" not in {
                row["name"]
                for row in db.execute("PRAGMA table_info(conversation_candidates)")
            }:
                db.execute(
                    "ALTER TABLE conversation_candidates ADD COLUMN idea_id INTEGER REFERENCES ideas(id)"
                )
            for table in ("ideas", "projects", "papers"):
                columns = {c["name"] for c in db.execute(f"PRAGMA table_info({table})")}
                if "stage" not in columns:
                    db.execute(
                        f"ALTER TABLE {table} ADD COLUMN stage TEXT NOT NULL DEFAULT '{STAGES[0]}'"
                    )
                if table == "ideas":
                    for field in ("paper_searched", "paper_error"):
                        if field not in columns:
                            db.execute(f"ALTER TABLE ideas ADD COLUMN {field} TEXT")
                    for field, sql_type, index_source in (
                        ("source_doi", "TEXT", _index_paper_source),
                        ("source_project", "TEXT COLLATE NOCASE", _index_project_source),
                    ):
                        if field not in columns:
                            db.execute(f"ALTER TABLE ideas ADD COLUMN {field} {sql_type}")
                            for row in db.execute(
                                "SELECT id,source_url FROM ideas WHERE origin='AI'"
                            ).fetchall():
                                index_source(db, row["id"], row["source_url"])
                        db.execute(
                            f"CREATE INDEX IF NOT EXISTS ideas_{field} ON ideas({field}) "
                            f"WHERE {field} IS NOT NULL"
                        )
            db.execute("INSERT OR IGNORE INTO config VALUES('board_revision','0')")
            if (
                seed
                and db.execute(
                    "INSERT OR IGNORE INTO config VALUES('initialized','1')"
                ).rowcount
            ):
                items = json.loads(
                    (PACKAGE / "examples.json").read_text(encoding="utf-8")
                )
                if not items:
                    return
                for item in items:
                    idea_id = _add(db, item, "精选")
                    if idea_id:
                        _project(db, item["project"], idea_id)
                db.execute(
                    "INSERT INTO runs(label,started,finished,summary) VALUES(?,?,?,?)",
                    (
                        "首次载入",
                        now(),
                        now(),
                        f"载入 {len(items)} 条精选灵感及公开项目记录",
                    ),
                )

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=8)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            yield db

    def schedule(self, value):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO config VALUES('schedule',?)", (value,))

    def set_stage(self, kind, card_id, stage):
        if stage not in STAGES:
            raise ValueError("请选择有效的看板阶段")
        if kind == "idea" and type(card_id) is int and 1 <= card_id < 2**63:
            table, key = "ideas", "id"
        elif kind == "project" and isinstance(card_id, str):
            table, key = "projects", "full_name"
        elif kind == "paper":
            table, key = "papers", "doi"
            card_id = normalize_doi(card_id)
        else:
            raise ValueError("看板卡片类型或编号无效")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            card = db.execute(
                f"SELECT stage FROM {table} WHERE {key}=?", (card_id,)
            ).fetchone()
            if not card:
                raise ValueError("找不到这张看板卡片")
            if card["stage"] != stage:
                db.execute(
                    f"UPDATE {table} SET stage=? WHERE {key}=?", (stage, card_id)
                )
                if kind == "idea":
                    db.execute(
                        "INSERT INTO idea_activity(idea_id,at,kind,previous,current) VALUES(?,?,'stage',?,?)",
                        (card_id, now(), card["stage"], stage),
                    )
                db.execute("UPDATE config SET value=value+1 WHERE key='board_revision'")
            revision = db.execute(
                "SELECT value FROM config WHERE key='board_revision'"
            ).fetchone()[0]
            return {"stage": stage, "board_revision": int(revision)}

    @staticmethod
    def _expire(db):
        threshold = (datetime.now().astimezone() - timedelta(minutes=45)).isoformat()
        db.execute(
            "UPDATE runs SET finished=?,error=? WHERE finished IS NULL AND started<?",
            (now(), "采集中断，请重试", threshold),
        )

    def start(self, label, idea_id=None, manual=None, query=None):
        with self.connect() as db:
            self._expire(db)
            if manual is not None:
                idea_id = _add(db, manual, "手动")
            if idea_id is not None:
                if type(idea_id) is not int or not 1 <= idea_id < 2**63:
                    raise ValueError("找不到这条灵感")
                idea = db.execute(
                    "SELECT origin,query FROM ideas WHERE id=?", (idea_id,)
                ).fetchone()
                if not idea:
                    raise ValueError("找不到这条灵感")
                if idea["origin"] in LOCAL_ORIGINS and query is None:
                    raise ValueError("本地灵感仅保存在本机，请先填写公开检索关键词")
            if db.execute(
                "SELECT 1 FROM runs WHERE idea_id IS ? AND finished IS NULL", (idea_id,)
            ).fetchone():
                raise ValueError("正在采集，请稍后查看")
            if query is not None:
                query = _field({"query": query}, "query", 100)
                if not query or not idea_id:
                    raise ValueError("请填写检索关键词")
                _check_query(query)
                if query != idea["query"]:
                    db.execute(
                        """UPDATE ideas SET query=?,searched=NULL,error=NULL,
                           paper_searched=NULL,paper_error=NULL WHERE id=?""",
                        (query, idea_id),
                    )
                    db.execute("DELETE FROM project_similarities WHERE idea_id=?", (idea_id,))
                    db.execute("DELETE FROM paper_similarities WHERE idea_id=?", (idea_id,))
            run = db.execute(
                "INSERT INTO runs(label,idea_id,started) VALUES(?,?,?)",
                (label, idea_id, now()),
            ).lastrowid
            return run, idea_id

    def claimed_search_ideas(self, run: int) -> set[int]:
        """Find single-idea jobs competing with a bulk run, beyond the UI history limit."""
        with self.connect() as db:
            return {
                row[0]
                for row in db.execute(
                    """SELECT idea_id FROM runs WHERE idea_id IS NOT NULL
                       AND (finished IS NULL OR id > ?)""",
                    (run,),
                )
            }

    def finish(self, run, summary, error=None):
        with self.connect() as db:
            db.execute(
                "UPDATE runs SET finished=?,summary=?,error=? WHERE id=?",
                (now(), summary, error, run),
            )

    def progress(self, run, summary):
        """Publish progress for a long-running collection without finishing it."""
        with self.connect() as db:
            db.execute(
                "UPDATE runs SET summary=? WHERE id=? AND finished IS NULL",
                (summary, run),
            )

    def add_ai(self, items):
        if not isinstance(items, list) or len(items) > 3:
            raise ValueError("每轮请导入 0 至 3 条灵感组成的 JSON 数组")
        with self.connect() as db:
            added = []
            for item in items:
                idea_id = _add(db, item, "AI")
                if idea_id:
                    added.append(idea_id)
                    source_url = item["source_url"].strip()
                    _index_paper_source(db, idea_id, source_url)
                    _index_project_source(db, idea_id, source_url)
            return added

    def fill_missing_similarities(self, scorer):
        """Backfill only unscored public links. Never hold a write lock during inference."""
        counts = {"project": 0, "paper": 0}
        pending = []
        with self.connect() as db:
            version = db.execute("PRAGMA data_version").fetchone()[0]
            for kind, links, key, fields in (
                ("project", "matches", "full_name", "r.description"),
                ("paper", "paper_matches", "doi", "r.title,r.abstract"),
            ):
                groups = {}
                for row in db.execute(
                    f"""SELECT m.idea_id,i.query,r.{key},{fields} FROM {links} m
                        JOIN ideas i ON i.id=m.idea_id JOIN {kind}s r USING({key})
                        LEFT JOIN {kind}_similarities s USING(idea_id,{key})
                        WHERE s.score IS NULL AND i.query!=''"""
                ):
                    item = dict(row)
                    group = item.pop("idea_id"), item.pop("query")
                    groups.setdefault(group, []).append(item)
                for (idea_id, query), records in groups.items():
                    for scored in scorer(query, records, papers=kind == "paper"):
                        pending.append((kind, idea_id, scored[key], scored["similarity"]))
                        counts[kind] += 1
            if pending:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA data_version").fetchone()[0] != version:
                    raise RuntimeError("评分期间看板数据有更新，请重试")
                for args in pending:
                    _save_similarity(db, *args)
                db.execute("UPDATE config SET value=value+1 WHERE key='board_revision'")
        return counts

    def save_search(self, idea_id, projects, error=None, *, query=None) -> bool:
        """Return False when the search terms changed while the request was in flight."""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if not _current_search(db, idea_id, query):
                return False
            for p in projects:
                _project(db, p, idea_id)
                _save_similarity(db, "project", idea_id, p["full_name"], p.get("similarity"))
            db.execute(
                "UPDATE ideas SET searched=?,error=? WHERE id=?",
                (now(), error, idea_id),
            )
            return True

    def save_project(self, p):
        with self.connect() as db:
            _project(db, p)

    def project_snapshot(self, name):
        """Resolve the canonical tracked name before any GitHub request."""
        if not isinstance(name, str) or not name.isascii():
            raise ValueError("无效的公开项目名称")
        with self.connect() as db:
            row = db.execute(
                """SELECT p.full_name, n.snapshot FROM projects p
                   LEFT JOIN project_networks n ON n.full_name=p.full_name
                   WHERE p.full_name=?""",
                (name,),
            ).fetchone()
        if not row:
            raise ValueError("项目全景只能分析当前看板中的公开项目")
        return row[0], json.loads(row[1]) if row[1] else None

    def save_project_snapshot(self, name, data):
        with self.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO project_networks(full_name,snapshot) VALUES(?,?)",
                (name, json.dumps(data, ensure_ascii=False)),
            )

    def save_paper_search(self, idea_id, papers, error=None, *, query=None) -> bool:
        """Keep past matches on failure. Return False for results from superseded terms."""
        if type(idea_id) is not int or not 1 <= idea_id < 2**63:
            raise ValueError("找不到这条灵感")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if not _current_search(db, idea_id, query):
                return False
            # Even malformed responses from an old query must not fail the current sync.
            if not isinstance(papers, list):
                raise ValueError("文献结果必须是数组")
            if error is not None and (
                not isinstance(error, str) or "\0" in error or len(error) > 500
            ):
                raise ValueError("文献检索错误无效")
            stamp = now()
            if not db.execute(
                "UPDATE ideas SET paper_searched=?,paper_error=? WHERE id=?",
                (stamp, error.strip() if isinstance(error, str) else None, idea_id),
            ).rowcount:
                raise ValueError("找不到这条灵感")
            for paper in papers:
                doi = _paper(db, paper, stamp)
                db.execute(
                    "INSERT OR IGNORE INTO paper_matches(idea_id,doi) VALUES(?,?)",
                    (idea_id, doi),
                )
                _save_similarity(db, "paper", idea_id, doi, paper.get("similarity"))
            return True

    def save_paper(self, paper):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            _paper(db, paper, now())

    @staticmethod
    def _expand_windows_junctions(path):
        """Expand junctions only, including a junction above an export folder."""
        current = Path(path.anchor)
        for name in path.parts[1:]:
            current /= name
            # st_reparse_tag also works on Python 3.10/3.11 without is_junction().
            tag = current.lstat().st_reparse_tag
            if tag == stat.IO_REPARSE_TAG_SYMLINK:
                raise ValueError("请选择真实的本地目录，不能使用符号链接")
            if tag == stat.IO_REPARSE_TAG_MOUNT_POINT:
                current = Path(os.readlink(current).removeprefix("\\\\?\\"))
                if not current.is_absolute() or current.drive.startswith("\\\\"):
                    raise ValueError("对话来源目录无效")
        return current

    @staticmethod
    def _conversation_path(root, *, allow_junctions=False):
        if (
            not isinstance(root, str)
            or not root.strip()
            or "\0" in root
            or root.strip().replace("\\", "/").startswith("//")
        ):
            raise ValueError("对话来源目录无效")
        try:
            path = Path(root.strip()).expanduser()
            if not path.is_absolute() or path == path.parent or ".." in path.parts:
                raise ValueError("请选择本地目录的绝对路径")
            # Pin the physical folder at registration. A later scan must never
            # follow a replacement junction at the previously authorized path.
            if allow_junctions and os.name == "nt":
                path = Radar._expand_windows_junctions(path)
            resolved = path.resolve(strict=True)
            if resolved == resolved.parent or resolved.drive.startswith("\\\\"):
                raise ValueError("对话来源目录无效")
            if path != resolved or not resolved.is_dir():
                raise ValueError("请选择真实的本地目录，不能使用符号链接")
        except (OSError, RuntimeError) as exc:
            raise ValueError("无法解析对话来源目录") from exc
        return str(resolved)

    def conversation_sources(self):
        with self.connect() as db:
            rows = db.execute(
                """SELECT s.*,max(c.last_seen_at) AS last_scan
                   FROM conversation_sources s LEFT JOIN conversation_cursors c
                   ON c.source_id=s.id WHERE s.root<>'' GROUP BY s.id ORDER BY provider,root"""
            )
            result = []
            for row in rows:
                item = dict(row)
                try:
                    item["config"] = json.loads(item.pop("config_json") or "{}")
                except (TypeError, ValueError):
                    item["config"] = {}
                item["enabled"] = bool(item["enabled"])
                result.append(item)
            return result

    def save_conversation_source(
        self, provider, root, *, enabled=True, consented=True, config=None
    ):
        if provider not in CONVERSATION_PROVIDERS:
            raise ValueError("不支持的对话来源")
        if type(enabled) is not bool or type(consented) is not bool:
            raise ValueError("对话来源开关无效")
        canonical_root = self._conversation_path(root, allow_junctions=True)
        if config is None:
            config = {}
        if not isinstance(config, dict):
            raise ValueError("对话来源配置无效")
        try:
            config_json = json.dumps(config, ensure_ascii=False, separators=(",", ":"))
        except (TypeError, ValueError) as exc:
            raise ValueError("对话来源配置无效") from exc
        consented_at = now() if consented else None
        with self.connect() as db:
            db.execute(
                """INSERT INTO conversation_sources
                   (provider,root,enabled,consented_at,config_json)
                   VALUES(?,?,?,?,?)
                   ON CONFLICT(provider,root) DO UPDATE SET
                   enabled=excluded.enabled,
                   consented_at=excluded.consented_at,
                   config_json=excluded.config_json""",
                (
                    provider,
                    canonical_root,
                    int(enabled),
                    consented_at,
                    config_json,
                ),
            )
            row = db.execute(
                """SELECT * FROM conversation_sources
                   WHERE provider=? AND root=?""",
                (provider, canonical_root),
            ).fetchone()
        item = dict(row)
        item["enabled"] = bool(item["enabled"])
        item["config"] = json.loads(item.pop("config_json") or "{}")
        return item

    def set_conversation_source(self, source_id, *, enabled=None, consented=None):
        if type(source_id) is not int or not 1 <= source_id < 2**63:
            raise ValueError("对话来源编号无效")
        if enabled is None and consented is None:
            raise ValueError("请提供来源更新内容")
        assignments = []
        values = []
        if enabled is not None:
            if type(enabled) is not bool:
                raise ValueError("对话来源开关无效")
            assignments.append("enabled=?")
            values.append(int(enabled))
        if consented is not None:
            if type(consented) is not bool:
                raise ValueError("对话来源授权无效")
            assignments.append("consented_at=?")
            values.append(now() if consented else None)
        values.append(source_id)
        with self.connect() as db:
            if not db.execute(
                f"UPDATE conversation_sources SET {','.join(assignments)} WHERE id=? AND root<>''",
                values,
            ).rowcount:
                raise ValueError("找不到对话来源")
        return next(
            source
            for source in self.conversation_sources()
            if source["id"] == source_id
        )

    def delete_conversation_source(self, source_id):
        if type(source_id) is not int or not 1 <= source_id < 2**63:
            raise ValueError("对话来源编号无效")
        with self.connect() as db:
            if not db.execute(
                "DELETE FROM conversation_sources WHERE id=? AND root<>''", (source_id,)
            ).rowcount:
                raise ValueError("找不到对话来源")
            # A pending summary may itself contain a short excerpt of the
            # removed conversation. Preserve shared candidates and decisions.
            db.execute(
                """DELETE FROM conversation_candidates WHERE status='new'
                   AND NOT EXISTS (SELECT 1 FROM conversation_evidence
                   WHERE candidate_id=conversation_candidates.id)"""
            )

    def conversation_cursors(self, source_id):
        if type(source_id) is not int or not 1 <= source_id < 2**63:
            raise ValueError("对话来源编号无效")
        with self.connect() as db:
            if not db.execute(
                "SELECT 1 FROM conversation_sources WHERE id=?", (source_id,)
            ).fetchone():
                raise ValueError("找不到对话来源")
            result = {}
            for row in db.execute(
                "SELECT locator_hash,cursor_json FROM conversation_cursors WHERE source_id=?",
                (source_id,),
            ):
                try:
                    result[row["locator_hash"]] = json.loads(row["cursor_json"])
                except (TypeError, ValueError):
                    result[row["locator_hash"]] = {}
            return result

    def save_conversation_scan(self, source_id, result):
        """Persist sanitized evidence and cursors atomically, counting only new rows.

        A source with root='' is a push-only client. It never grants file access.
        Both client imports and local scans supply dictionaries as candidates.
        """
        from .conversations.redaction import content_hash, message_hash, redact_text

        if type(source_id) is not int or not 1 <= source_id < 2**63:
            raise ValueError("对话来源编号无效")
        if not isinstance(result, dict):
            result = vars(result)
        added = []
        evidence_count = 0
        cursors = result.get("cursors", {})
        issues = result.get("issues", ())
        stamp = now()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            source = db.execute(
                "SELECT * FROM conversation_sources WHERE id=?", (source_id,)
            ).fetchone()
            if not source or (
                source["root"] and not (source["enabled"] and source["consented_at"])
            ):
                raise ValueError("对话来源不存在或已停用")
            for candidate in result.get("candidates", ()):
                title = redact_text(candidate.get("title", "")).strip()[:60]
                detail = redact_text(candidate.get("detail", "")).strip()[:500]
                if not title_key(title) or not detail:
                    continue
                category = candidate.get("category")
                if category not in CATEGORIES:
                    category = "其他"
                query = redact_text(candidate.get("query", "")).strip()[:100]
                canonical = candidate.get("canonical_hash") or candidate.get(
                    "content_hash"
                )
                if not isinstance(canonical, str) or not re.fullmatch(
                    "[a-f0-9]{64}", canonical
                ):
                    canonical = content_hash(title + "\n" + detail)
                try:
                    score = min(1.0, max(0.0, float(candidate.get("score", 0))))
                except (ValueError, TypeError, OverflowError):
                    score = 0.0
                candidate_id = None
                for entry in candidate.get("evidence") or [candidate]:
                    conversation_id = redact_text(
                        str(
                            entry.get("conversation_id")
                            or candidate.get("conversation_id")
                            or ""
                        )
                    )[:160]
                    message_id = redact_text(
                        str(
                            entry.get("message_id") or candidate.get("message_id") or ""
                        )
                    )[:160]
                    excerpt = redact_text(
                        entry.get("redacted_excerpt") or entry.get("excerpt") or detail
                    ).strip()[:500]
                    if not conversation_id or not message_id or not excerpt:
                        continue
                    # A replay can change wording. The native identity still wins.
                    if db.execute(
                        """SELECT 1 FROM conversation_evidence e
                           JOIN conversation_sources s ON s.id=e.source_id
                           WHERE s.provider=? AND e.conversation_id=? AND e.message_id=?""",
                        (source["provider"], conversation_id, message_id),
                    ).fetchone():
                        continue
                    if candidate_id is None:
                        inserted = db.execute(
                            """INSERT OR IGNORE INTO conversation_candidates
                               (canonical_hash,title,detail,category,query,score,created,updated)
                               VALUES(?,?,?,?,?,?,?,?)""",
                            (
                                canonical,
                                title,
                                detail,
                                category,
                                query,
                                score,
                                stamp,
                                stamp,
                            ),
                        )
                        if inserted.rowcount:
                            candidate_id = inserted.lastrowid
                            added.append(candidate_id)
                        else:
                            candidate_id = db.execute(
                                "SELECT id FROM conversation_candidates WHERE canonical_hash=?",
                                (canonical,),
                            ).fetchone()[0]
                    observed = (
                        entry.get("observed_at") or entry.get("created_at") or stamp
                    )
                    try:
                        datetime.fromisoformat(str(observed).replace("Z", "+00:00"))
                    except ValueError:
                        observed = stamp
                    locator = str(
                        entry.get("locator_hash")
                        or entry.get("source_locator")
                        or conversation_id
                    )
                    digest = message_hash(
                        source["provider"], conversation_id, message_id, excerpt
                    )
                    db.execute(
                        """INSERT INTO conversation_evidence
                           (candidate_id,source_id,conversation_id,message_id,
                            message_hash,redacted_excerpt,observed_at,locator_hash)
                           VALUES(?,?,?,?,?,?,?,?)""",
                        (
                            candidate_id,
                            source_id,
                            conversation_id,
                            message_id,
                            digest,
                            excerpt,
                            observed,
                            content_hash(locator),
                        ),
                    )
                    evidence_count += 1
            for key, cursor in cursors.items():
                data = cursor if isinstance(cursor, dict) else cursor.to_dict()
                db.execute(
                    """INSERT INTO conversation_cursors
                       (source_id,locator_hash,cursor_json,parser_version,last_seen_at,last_error)
                       VALUES(?,?,?,?,?,NULL)
                       ON CONFLICT(source_id,locator_hash) DO UPDATE SET
                       cursor_json=excluded.cursor_json,
                       parser_version=excluded.parser_version,
                       last_seen_at=excluded.last_seen_at,last_error=NULL""",
                    (
                        source_id,
                        key,
                        json.dumps(data),
                        data.get("parser_version", "1"),
                        stamp,
                    ),
                )
        return {
            "candidates": len(added),
            "evidence": evidence_count,
            "cursors": len(cursors),
            "issues": len(issues),
            "candidate_ids": added,
        }

    def conversation_candidates(self, status=None, limit=100):
        if status is not None and status not in CONVERSATION_CANDIDATE_STATUSES:
            raise ValueError("候选状态无效")
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("候选数量无效")
        with self.connect() as db:
            where = "WHERE status=?" if status else ""
            params = (status, limit) if status else (limit,)
            rows = db.execute(
                f"""SELECT * FROM conversation_candidates {where}
                    ORDER BY CASE status WHEN 'new' THEN 0 ELSE 1 END,
                             updated DESC,id DESC LIMIT ?""",
                params,
            )
            result = [dict(row, evidence=[]) for row in rows]
            by_id = {row["id"]: row for row in result}
            if by_id:
                marks = ",".join("?" for _ in by_id)
                for evidence in db.execute(
                    f"""SELECT e.*,s.provider
                        FROM conversation_evidence e
                        JOIN conversation_sources s ON s.id=e.source_id
                        WHERE e.candidate_id IN ({marks})
                        ORDER BY e.observed_at DESC""",
                    tuple(by_id),
                ):
                    item = dict(evidence)
                    by_id[item["candidate_id"]]["evidence"].append(item)
            return result

    @staticmethod
    def _pending_count(db):
        return db.execute(
            "SELECT count(*) FROM conversation_candidates WHERE status='new'"
        ).fetchone()[0]

    def conversation_state(self):
        """Local review data. Never included in state(), brief() or public searches."""
        with self.connect() as db:
            self._expire(db)
            pending = self._pending_count(db)
            row = db.execute(
                "SELECT * FROM runs WHERE label='对话扫描' ORDER BY id DESC LIMIT 1"
            ).fetchone()
        scan = None
        if row:
            status = (
                "failed"
                if row["error"]
                else "completed"
                if row["finished"]
                else "running"
            )
            scan = dict(row, status=status, running=not row["finished"])
        return {
            "pending": pending,
            "sources": self.conversation_sources(),
            "candidates": self.conversation_candidates(status="new", limit=500),
            "scan": scan,
        }

    def review_conversation_candidate(self, candidate_id, action, idea_id=None, *, edits=None):
        """Review one pending candidate, linking any accepted evidence locally."""
        if type(candidate_id) is not int or not 1 <= candidate_id < 2**63:
            raise ValueError("候选编号无效")
        if action not in ("accept", "ignore", "merge", "delete"):
            raise ValueError("候选操作无效")
        if action == "merge" and (type(idea_id) is not int or not 1 <= idea_id < 2**63):
            raise ValueError("灵感编号无效")
        if edits is not None:
            if (
                action != "accept"
                or not isinstance(edits, dict)
                or not edits
                or set(edits) - {"title", "detail", "category"}
            ):
                raise ValueError("请求字段无效")
            from .conversations.redaction import redact_text

            limits = {"title": 60, "detail": 500, "category": 20}
            edits = {
                key: redact_text(_field(edits, key, limits[key])) for key in edits
            }
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            candidate = db.execute(
                "SELECT * FROM conversation_candidates WHERE id=? AND status='new'",
                (candidate_id,),
            ).fetchone()
            if not candidate:
                raise ValueError("候选不存在或已处理")
            if action == "delete":
                db.execute(
                    "DELETE FROM conversation_candidates WHERE id=?", (candidate_id,)
                )
                return {"candidate_id": candidate_id, "status": "deleted"}
            if action == "accept":
                # Review edits apply to the new idea only. Keep the original
                # evidence and digest so replaying a renamed idea is harmless.
                idea_id = _add(db, dict(candidate) | (edits or {}), "对话采集")
                if idea_id is None:
                    raise ValueError("灵感库已存在同名灵感，请改名后收录或选择合并")
                status = "accepted"
            elif action == "merge":
                idea = db.execute(
                    "SELECT detail FROM ideas WHERE id=?", (idea_id,)
                ).fetchone()
                if not idea:
                    raise ValueError("找不到这条灵感")
                details = idea["detail"]
                if candidate["detail"] not in details:
                    details = "\n\n".join(filter(None, [details, candidate["detail"]]))
                    if len(details) > 500:
                        raise ValueError("合并后的描述超过 500 字，请单独收录此候选")
                    db.execute(
                        "UPDATE ideas SET detail=? WHERE id=?", (details, idea_id)
                    )
                status = "merged"
            else:
                status = "dismissed"
                idea_id = None
            db.execute(
                "UPDATE conversation_candidates SET status=?,idea_id=?,updated=? WHERE id=?",
                (status, idea_id, now(), candidate_id),
            )
            if idea_id:
                db.execute("UPDATE config SET value=value+1 WHERE key='board_revision'")
            return {"candidate_id": candidate_id, "idea_id": idea_id, "status": status}

    def deployment_candidates(self, names):
        from .github import _validate_name

        if (
            not isinstance(names, list)
            or not 1 <= len(names) <= 30
            or not all(isinstance(n, str) for n in names)
            or len(set(names)) != len(names)
        ):
            raise ValueError("请选择 1 至 30 个不同的关联项目")
        items = []
        with self.connect() as db:
            for name in names:
                try:
                    _validate_name(name)
                except RuntimeError as exc:
                    raise ValueError("无效的公开项目名称") from exc
                row = db.execute(
                    """SELECT language FROM projects p WHERE full_name=? COLLATE BINARY
                       AND archived=0 AND EXISTS (SELECT 1 FROM matches m
                       WHERE m.full_name=p.full_name)""",
                    (name,),
                ).fetchone()
                if not row:
                    raise ValueError("只能选择已关联且未归档的项目")
                urls = db.execute(
                    """SELECT url FROM events WHERE full_name=? AND kind='commit'
                       ORDER BY at DESC,rowid DESC""",
                    (name,),
                )
                prefix = f"https://github.com/{name}/commit/"
                sha = next(
                    (
                        u[0][len(prefix) :]
                        for u in urls
                        if u[0].startswith(prefix)
                        and re.fullmatch("[a-f0-9]{40}", u[0][len(prefix) :])
                    ),
                    None,
                )
                if not sha:
                    raise ValueError(f"{name} 尚无可固定的提交，请先更新项目")
                profile = {
                    "Python": "Python",
                    "JavaScript": "Node",
                    "TypeScript": "Node",
                    "Go": "Go",
                }.get(row["language"], "Static")
                items.append(dict(full_name=name, sha=sha, profile=profile))
        return items

    def deployment_plan(self, names, plan, *, candidates=None):
        rows = candidates or self.deployment_candidates(names)
        with self.connect() as db:
            batch = db.execute(
                "INSERT INTO deployment_batches(title,created,status,plan) VALUES(?,?,?,?)",
                ("相似项目批量部署比较", now(), "待批准", json.dumps(plan)),
            ).lastrowid
            db.executemany(
                "INSERT INTO deployment_items(batch_id,full_name,sha,profile,status) VALUES(?,?,?,?,?)",
                [
                    (batch, r["full_name"], r["sha"], r["profile"], "待部署")
                    for r in rows
                ],
            )
        return self.deployment(batch)

    def deployment(self, batch_id=None):
        with self.connect() as db:
            if batch_id is None:
                rows = db.execute(
                    "SELECT * FROM deployment_batches ORDER BY id DESC LIMIT 50"
                )
            else:
                rows = db.execute(
                    "SELECT * FROM deployment_batches WHERE id=?", (batch_id,)
                )
            batches = {
                r["id"]: dict(r, plan=json.loads(r["plan"]), items=[]) for r in rows
            }
            if batches:
                placeholders = ",".join("?" for _ in batches)
                for item in db.execute(
                    f"SELECT * FROM deployment_items WHERE batch_id IN ({placeholders}) ORDER BY id",
                    tuple(batches),
                ):
                    batches[item["batch_id"]]["items"].append(dict(item))
            return list(batches.values()) if batch_id is None else batches.get(batch_id)

    def approve_deployment(self, batch_id, confirmation):
        if confirmation != "批准部署":
            raise ValueError("请输入“批准部署”以确认")
        if type(batch_id) is not int or not 1 <= batch_id < 2**63:
            raise ValueError("部署编号无效")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute(
                "SELECT 1 FROM deployment_batches WHERE status IN ('排队中','运行中')"
            ).fetchone():
                raise ValueError("已有批次在执行，请等待完成")
            if not db.execute(
                """UPDATE deployment_batches SET approved=?,status='排队中'
                   WHERE id=? AND status='待批准' AND approved IS NULL""",
                (now(), batch_id),
            ).rowcount:
                raise ValueError("计划不存在或已处理，请重新预览")
        return self.deployment(batch_id)

    def start_deployment(self, batch_id):
        with self.connect() as db:
            return (
                db.execute(
                    """UPDATE deployment_batches SET status='运行中',started=?
                   WHERE id=? AND approved IS NOT NULL AND status='排队中'""",
                    (now(), batch_id),
                ).rowcount
                == 1
            )

    def finish_deployment(self, batch_id, status, summary=None, error=None):
        with self.connect() as db:
            db.execute(
                """UPDATE deployment_items SET status='skipped',detail=?,finished=?
                   WHERE batch_id=? AND finished IS NULL""",
                (error or "未执行", now(), batch_id),
            )
            db.execute(
                "UPDATE deployment_batches SET status=?,finished=?,summary=?,error=? WHERE id=?",
                (status, now(), summary, error, batch_id),
            )

    def interrupt_deployments(self):
        # Called only after acquiring the unique dashboard listener for this DB.
        with self.connect() as db:
            ids = [
                r[0]
                for r in db.execute(
                    "SELECT id FROM deployment_batches WHERE status IN ('排队中','运行中')"
                )
            ]
        for batch_id in ids:
            self.finish_deployment(
                batch_id, "已中断", error="服务重启，请重新生成计划并批准"
            )

    def save_deployment_item(self, item_id, status, detail):
        stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
        with self.connect() as db:
            db.execute(
                """UPDATE deployment_items SET status=?,detail=?,started=coalesce(started,?),finished=?
                   WHERE id=? AND finished IS NULL""",
                (
                    status,
                    detail,
                    stamp,
                    None if status == "running" else stamp,
                    item_id,
                ),
            )

    def paper_references(self):
        """Read graph evidence on demand, not on every board poll."""
        refs = {}
        with self.connect() as db:
            for doi, cited in db.execute(
                "SELECT doi,cited_doi FROM paper_references ORDER BY doi,cited_doi"
            ):
                refs.setdefault(doi, []).append(cited)
        return refs

    def state(self):
        with self.connect() as db:
            self._expire(db)
            ideas = [
                dict(i)
                for i in db.execute(
                    """SELECT id,title,category,detail,query,origin,created,source_url,
                   source_date,searched,error,paper_searched,paper_error,stage,
                   (SELECT at FROM idea_activity WHERE idea_id=ideas.id ORDER BY id DESC LIMIT 1) AS last_activity
                   FROM ideas ORDER BY id DESC"""
                )
            ]
            tracked = {
                row["idea_id"]: {"count": row["total"], "unavailable": row["unavailable"]}
                for row in db.execute(
                    """SELECT idea_id, count(*) AS total,
                       sum(status!='present' OR NOT enabled OR error IS NOT NULL) AS unavailable
                       FROM knowledge_notes JOIN knowledge_sources ON source_id=knowledge_sources.id
                       WHERE idea_id IS NOT NULL GROUP BY idea_id"""
                )
            }
            for item in ideas:
                if item["id"] in tracked:
                    item["notes"] = tracked[item["id"]]
            projects = {
                p["full_name"].lower(): dict(p, ideas=[], events=[])
                for p in db.execute("SELECT * FROM projects ORDER BY rowid")
            }
            for row in db.execute(
                """SELECT * FROM matches LEFT JOIN project_similarities
                   USING(idea_id,full_name) ORDER BY idea_id DESC"""
            ):
                _attach_match(projects[row["full_name"].lower()], row)
            for e in db.execute("SELECT * FROM events ORDER BY at DESC,rowid DESC"):
                projects[e["full_name"].lower()]["events"].append(
                    {k: e[k] for k in ("at", "kind", "text", "url")}
                )
            papers = {
                p["doi"]: dict(p, ideas=[], events=[])
                for p in db.execute("SELECT * FROM papers ORDER BY rowid")
            }
            for row in db.execute(
                """SELECT * FROM paper_matches LEFT JOIN paper_similarities
                   USING(idea_id,doi) ORDER BY idea_id DESC"""
            ):
                _attach_match(papers[row["doi"]], row)
            for e in db.execute("SELECT * FROM paper_events ORDER BY at DESC,rowid DESC"):
                papers[e["doi"]]["events"].append(
                    {k: e[k] for k in ("at", "kind", "text", "url")}
                )
            runs = [
                dict(r)
                for r in db.execute(
                    "SELECT * FROM runs ORDER BY finished IS NULL DESC,id DESC LIMIT 100"
                )
            ]
            config = dict(db.execute("SELECT * FROM config"))
            return {
                "categories": CATEGORIES,
                "stages": list(STAGES),
                "conversation_pending": self._pending_count(db),
                "board_revision": int(config["board_revision"]),
                "ideas": ideas,
                "projects": list(projects.values()),
                "papers": list(papers.values()),
                "runs": runs,
                "today": date.today().isoformat(),
                "schedule": config.get("schedule"),
                "deployments": self.deployment(),
            }

    def assistant_state(self):
        """A reduced index for assistants. A merged idea keeps its old origin,
        so never send descriptions, even for an otherwise public idea.
        """
        state = self.state()
        for item in state["ideas"]:
            item.pop("detail")
            item.pop("query")
            item.pop("notes", None)
            item.pop("last_activity", None)
            item["error"] = bool(item["error"])
            item["paper_error"] = bool(item["paper_error"])
            if item["origin"] in LOCAL_ORIGINS:
                item.pop("title")
        for run in state["runs"]:
            run["error"] = bool(run["error"])
        for records in (state["projects"], state["papers"]):
            for record in records:
                record.pop("similarities", None)
        return {
            key: state[key]
            for key in ("categories", "stages", "ideas", "projects", "papers", "runs", "today")
        }

    def brief(self):
        state = self.state()
        used = {i["source_url"] for i in state["ideas"]}
        events = [
            dict(project=p["full_name"], **event)
            for p in state["projects"]
            for event in p["events"][:5]
            if event["url"] not in used and event["kind"] in ("commit", "release")
        ]
        return {
            "today": state["today"],
            "topics": list(TOPICS),
            "categories": list(CATEGORIES),
            "titles": [i["title"] for i in state["ideas"] if i["origin"] not in LOCAL_ORIGINS][
                :100
            ],
            "public_titles": [
                i["title"] for i in state["ideas"] if i["origin"] in ("精选", "AI")
            ][:100],
            "recent": sorted(events, key=lambda e: e["at"], reverse=True)[:25],
        }
