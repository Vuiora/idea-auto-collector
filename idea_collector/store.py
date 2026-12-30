"""Local evidence and ideas shared by the web UI and the daily collector."""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from .config import CATEGORIES, TOPICS, title_key
from .paths import DATABASE, PACKAGE

STAGES = ("待评估", "调研中", "验证中", "已采纳")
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
"""


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _field(item, key, limit):
    value = item.get(key, "")
    if not isinstance(value, str) or len(value.strip()) > limit or "\0" in value:
        raise ValueError(f"{key} 格式无效或超过 {limit} 字")
    return value.strip()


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
    if origin != "手动":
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
    return (
        title,
        key,
        _field(item, "detail", 500),
        category,
        _field(item, "query", 100) or title,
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


def _project(db, p, idea_id=None):
    name = p["full_name"]
    db.execute(
        """INSERT INTO projects(full_name,url,description,stars,language,pushed_at,
           archived,checked) VALUES(?,?,?,?,?,?,?,?)
           ON CONFLICT(full_name) DO UPDATE SET
           stars=excluded.stars, pushed_at=excluded.pushed_at, archived=excluded.archived,
           description=coalesce(nullif(projects.description,''),excluded.description),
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
    if idea_id:
        db.execute("INSERT OR IGNORE INTO matches VALUES(?,?)", (idea_id, name))
    events = list(p.get("events", ()))
    if p.get("release"):
        events.append(p["release"])
    if p.get("activity_at"):
        events.append(
            dict(at=p["activity_at"], text=p["activity"], url=p["activity_url"])
        )
    for event in events:
        url = event["url"]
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


class Radar:
    def __init__(self, path=DATABASE, seed=True):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript(SCHEMA)
            # The dashboard and daily collector may upgrade the same database at once.
            db.execute("BEGIN IMMEDIATE")
            for table in ("ideas", "projects"):
                columns = db.execute(f"PRAGMA table_info({table})")
                if "stage" not in {column["name"] for column in columns}:
                    db.execute(
                        f"ALTER TABLE {table} ADD COLUMN stage TEXT NOT NULL DEFAULT '{STAGES[0]}'"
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
                if (
                    type(idea_id) is not int
                    or not 1 <= idea_id < 2**63
                    or not db.execute(
                        "SELECT id FROM ideas WHERE id=?", (idea_id,)
                    ).fetchone()
                ):
                    raise ValueError("找不到这条灵感")
            if db.execute(
                "SELECT 1 FROM runs WHERE idea_id IS ? AND finished IS NULL", (idea_id,)
            ).fetchone():
                raise ValueError("正在采集，请稍后查看")
            if query is not None:
                query = _field({"query": query}, "query", 100)
                if not query or not idea_id:
                    raise ValueError("请填写检索关键词")
                db.execute("UPDATE ideas SET query=? WHERE id=?", (query, idea_id))
            run = db.execute(
                "INSERT INTO runs(label,idea_id,started) VALUES(?,?,?)",
                (label, idea_id, now()),
            ).lastrowid
            return run, idea_id

    def finish(self, run, summary, error=None):
        with self.connect() as db:
            db.execute(
                "UPDATE runs SET finished=?,summary=?,error=? WHERE id=?",
                (now(), summary, error, run),
            )

    def add_ai(self, items):
        if not isinstance(items, list) or len(items) > 3:
            raise ValueError("每天请导入 0 至 3 条灵感组成的 JSON 数组")
        with self.connect() as db:
            added = []
            for item in items:
                idea_id = _add(db, item, "AI")
                if idea_id:
                    added.append(idea_id)
                    db.execute(
                        """INSERT OR IGNORE INTO matches SELECT ?,full_name FROM projects
                           WHERE lower(substr(?,1,length(url)+1))=lower(url || '/')""",
                        (idea_id, item["source_url"]),
                    )
            return added

    def save_search(self, idea_id, projects, error=None):
        with self.connect() as db:
            for p in projects:
                _project(db, p, idea_id)
            db.execute(
                "UPDATE ideas SET searched=?,error=? WHERE id=?",
                (now(), error, idea_id),
            )

    def save_project(self, p):
        with self.connect() as db:
            _project(db, p)

    def state(self):
        with self.connect() as db:
            self._expire(db)
            ideas = [
                dict(i)
                for i in db.execute(
                    """SELECT id,title,category,detail,query,origin,created,source_url,
                   source_date,searched,error,stage FROM ideas ORDER BY id DESC"""
                )
            ]
            projects = {
                p["full_name"].lower(): dict(p, ideas=[], events=[])
                for p in db.execute("SELECT * FROM projects ORDER BY rowid")
            }
            for row in db.execute("SELECT * FROM matches ORDER BY idea_id DESC"):
                projects[row["full_name"].lower()]["ideas"].append(row["idea_id"])
            for e in db.execute("SELECT * FROM events ORDER BY at DESC,rowid DESC"):
                projects[e["full_name"].lower()]["events"].append(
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
                "board_revision": int(config["board_revision"]),
                "ideas": ideas,
                "projects": list(projects.values()),
                "runs": runs,
                "today": date.today().isoformat(),
                "schedule": config.get("schedule"),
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
            "titles": [i["title"] for i in state["ideas"][:100]],
            "public_titles": [
                i["title"] for i in state["ideas"] if i["origin"] != "手动"
            ][:100],
            "recent": sorted(events, key=lambda e: e["at"], reverse=True)[:25],
        }
