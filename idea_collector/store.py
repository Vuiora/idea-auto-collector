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
                "deployments": self.deployment(),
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
