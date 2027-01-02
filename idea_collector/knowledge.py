"""Read-only Markdown libraries, local idea links and follow-up history."""

from __future__ import annotations

import sqlite3
import threading
import time
from collections import Counter
from pathlib import Path
from urllib.parse import quote

from .config import title_key
from .store import _add, now
from .vault_reader import normalize_root, normalize_tag, scan_notes


def _event(db, idea_id, note_id, kind):
    if idea_id:
        db.execute(
            "INSERT INTO idea_activity(idea_id,note_id,at,kind) VALUES(?,?,?,?)",
            (idea_id, note_id, now(), kind),
        )


def _track(db, note, *, automatic=False):
    # A title collision is a choice for the owner, never permission to merge.
    idea_id = _add(db, note, "知识库") if title_key(note["title"]) else None
    if not idea_id:
        if automatic:
            return
        raise ValueError("笔记标题无效或已有同名灵感，请关联已有灵感或修改笔记标题")
    db.execute(
        "UPDATE knowledge_notes SET idea_id=?,managed=1,ignored=0 WHERE id=?",
        (idea_id, note["id"]),
    )
    _event(db, idea_id, note["id"], "created")


def _sync_content(db, old, new):
    """Only mirror fields still owned by this note. Never overwrite a merged excerpt."""
    if not old["managed"] or not old["idea_id"]:
        return
    idea_id = old["idea_id"]
    key = title_key(new["title"])
    if key and new["title"] != old["title"]:
        db.execute(
            "UPDATE OR IGNORE ideas SET title=?, title_key=? WHERE id=? AND origin='知识库'",
            (new["title"], key, idea_id),
        )
    db.execute(
        "UPDATE ideas SET detail=? WHERE id=? AND detail=? AND origin='知识库'",
        (new["detail"], idea_id, old["detail"]),
    )


def _pair_notes(old, incoming):
    # Prefer explicit, unambiguous IDs (including two notes swapping paths).
    # A unique content match also survives a move without any front matter.
    remaining = {r["id"]: r for r in old}
    paired = {}
    for field in ("uid", "path", "digest"):
        counts = Counter(n[field] for n in incoming)
        old_counts = Counter(n[field] for n in remaining.values())
        index = {r[field]: r for r in remaining.values() if r[field] and old_counts[r[field]] == 1}
        for item in incoming:
            key = item[field]
            if item["path"] in paired or counts[key] != 1 or key not in index:
                continue
            match = index[key]
            if item["uid"] and match["uid"] and item["uid"] != match["uid"]:
                continue
            paired[item["path"]] = match
            del remaining[match["id"]]
    return paired, remaining.values()


def _apply(db, source, incoming, skipped):
    sid = source["id"]
    old = db.execute("SELECT * FROM knowledge_notes WHERE source_id=?", (sid,)).fetchall()
    paired, absent = _pair_notes(old, incoming)
    before = db.total_changes
    for note in incoming:
        prior = paired.get(note["path"])
        if not prior:
            cursor = db.execute(
                """INSERT INTO knowledge_notes(source_id,path,uid,digest,modified,title,detail)
                   VALUES(:source_id,:path,:uid,:digest,:modified,:title,:detail)""",
                dict(note, source_id=sid),
            )
            if source["auto_import"]:
                _track(db, dict(note, id=cursor.lastrowid), automatic=True)
            continue
        changed = note["digest"] != prior["digest"]
        moved = note["path"] != prior["path"]
        if prior["status"] != "present":
            _event(db, prior["idea_id"], prior["id"], "returned")
        elif not changed and not moved and note["modified"] == prior["modified"]:
            continue
        if moved:
            _event(db, prior["idea_id"], prior["id"], "moved")
        if changed or note["title"] != prior["title"]:
            _sync_content(db, prior, note)
            _event(db, prior["idea_id"], prior["id"], "updated")
        db.execute(
            """UPDATE knowledge_notes SET path=:path,uid=:uid,digest=:digest,
               modified=:modified,title=:title,detail=:detail,status='present' WHERE id=:id""",
            dict(note, id=prior["id"]),
        )
    for note in absent:
        status = "unknown" if skipped else "missing"
        if note["status"] != status:
            db.execute("UPDATE knowledge_notes SET status=? WHERE id=?", (status, note["id"]))
            _event(db, note["idea_id"], note["id"], status)
    if db.total_changes != before or source["error"]:
        _revision(db)
    db.execute(
        "UPDATE knowledge_sources SET skipped=?,last_scan=?,error=NULL WHERE id=?",
        (skipped, now(), sid),
    )


def _revision(db):
    db.execute("UPDATE config SET value=value+1 WHERE key='board_revision'")


def _positive(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError("编号无效")
    return value


def _source(db, sid):
    row = db.execute("SELECT * FROM knowledge_sources WHERE id=?", (sid,)).fetchone()
    if not row:
        raise ValueError("找不到知识库")
    return row


def _edit_link(db, data):
    note = db.execute("SELECT * FROM knowledge_notes WHERE id=?", (data["id"],)).fetchone()
    if not note:
        raise ValueError("找不到笔记")
    action = data["action"]
    if action == "unlink":
        _event(db, note["idea_id"], note["id"], "unlinked")
        db.execute(
            "UPDATE knowledge_notes SET idea_id=NULL,managed=0,ignored=1 WHERE id=?", (note["id"],)
        )
        return
    if note["status"] != "present" or note["idea_id"]:
        raise ValueError("这条笔记已关联或暂不可用")
    if action == "track":
        _track(db, dict(note))
        return
    idea_id = _positive(data["idea_id"])
    if not db.execute("SELECT 1 FROM ideas WHERE id=?", (idea_id,)).fetchone():
        raise ValueError("找不到这条灵感")
    db.execute(
        "UPDATE knowledge_notes SET idea_id=?,ignored=0 WHERE id=?", (idea_id, note["id"])
    )
    _event(db, idea_id, note["id"], "linked")


def _history(db, idea_id):
    notes = []
    for row in db.execute(
        """SELECT n.id,n.path,n.title,n.detail,n.status,n.modified,n.managed,
           s.root,s.provider,s.last_scan,s.enabled,s.error
           FROM knowledge_notes n JOIN knowledge_sources s ON s.id=n.source_id
           WHERE n.idea_id=? ORDER BY n.modified DESC""", (idea_id,)
    ):
        note = dict(row)
        full = str(Path(note.pop("root")) / note["path"])
        note["absolute_path"] = full
        if note["provider"] == "obsidian" and note["status"] == "present":
            note["uri"] = "obsidian://open?path=" + quote(full, safe="")
        notes.append(note)
    events = db.execute(
        """SELECT a.at,a.kind,a.previous,a.current,n.path FROM idea_activity a
           LEFT JOIN knowledge_notes n ON n.id=a.note_id
           WHERE a.idea_id=? ORDER BY a.id DESC LIMIT 50""", (idea_id,)
    )
    return {"notes": notes, "events": [dict(row) for row in events]}


class Knowledge:
    """One reader per local dashboard. Disk scans do not hold SQLite write locks."""

    def __init__(self, store):
        self.store = store
        self.lock = threading.Lock()
        self.next_check = 0.0
        self.stopped = threading.Event()
        self.worker = None

    def tick(self):
        current = time.monotonic()
        if self.stopped.is_set() or current < self.next_check:
            return
        if self.worker and self.worker.is_alive():
            return
        self.next_check = current + 300
        self.worker = threading.Thread(target=self._refresh, daemon=True, name="knowledge-sync")
        self.worker.start()

    def _refresh(self):
        try:
            with self.store.connect() as db:
                ids = [r[0] for r in db.execute("SELECT id FROM knowledge_sources WHERE enabled=1")]
            for sid in ids:
                if self.stopped.is_set():
                    return
                with self.lock:
                    try:
                        self._sync(sid)
                    except ValueError:
                        # The user may have paused or disconnected it since the snapshot.
                        continue
        except sqlite3.Error:
            # A later scan will retry if the database is busy or shutting down.
            return

    def _sync(self, sid):
        with self.store.connect() as db:
            source = _source(db, sid)
        if not source["enabled"]:
            raise ValueError("请先恢复知识库同步")
        try:
            notes, skipped = scan_notes(source["root"], source["provider"], source["tag"])
        except (OSError, ValueError) as exc:
            error = str(exc) if isinstance(exc, ValueError) else "无法读取知识库目录"
            with self.store.connect() as db:
                db.execute("UPDATE knowledge_sources SET error=? WHERE id=?", (error, sid))
                if error != source["error"]:
                    _revision(db)
            return
        if self.stopped.is_set():
            return
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = _source(db, sid)
            if current["enabled"] and current["last_scan"] == source["last_scan"]:
                _apply(db, current, notes, skipped)

    def _connect(self, data):
        provider = data["provider"]
        tag = normalize_tag(data["tag"])
        auto = data["auto_import"]
        if type(auto) is not bool or (auto and not tag):
            raise ValueError("自动追踪需要指定标签")
        root = normalize_root(data["root"])
        with self.store.connect() as db:
            if any(Path(r[0]) == Path(root) for r in db.execute("SELECT root FROM knowledge_sources")):
                raise ValueError("已连接这个知识库目录")
        notes, skipped = scan_notes(root, provider, tag)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            sid = db.execute(
                "INSERT INTO knowledge_sources(root,provider,tag,auto_import) VALUES(?,?,?,?)",
                (root, provider, tag, auto),
            ).lastrowid
            _apply(db, _source(db, sid), notes, skipped)

    def _change(self, data):
        action = data["action"]
        if action == "connect":
            self._connect(data)
            return
        sid = _positive(data["id"])
        if action == "sync":
            self._sync(sid)
            return
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if action in {"track", "link", "unlink"}:
                _edit_link(db, data)
            else:
                _source(db, sid)
                if action == "disconnect":
                    db.execute("DELETE FROM knowledge_sources WHERE id=?", (sid,))
                else:
                    db.execute("UPDATE knowledge_sources SET enabled=? WHERE id=?", (action == "resume", sid))
            _revision(db)
        if action == "resume":
            self._sync(sid)

    def request(self, data):
        action = data.get("action")
        fields = {
            "connect": {"root", "provider", "tag", "auto_import"},
            "link": {"id", "idea_id"}, "list": set(), "history": {"idea_id"},
            **{k: {"id"} for k in ("sync", "pause", "resume", "disconnect", "track", "unlink")},
        }
        if not isinstance(action, str) or action not in fields or set(data) != fields[action] | {"action"}:
            raise ValueError("请求字段无效")
        if action == "history":
            with self.store.connect() as db:
                return _history(db, _positive(data["idea_id"]))
        if action != "list":
            with self.lock:
                self._change(data)
        with self.store.connect() as db:
            db.execute("BEGIN")
            sources = db.execute("SELECT * FROM knowledge_sources ORDER BY id DESC").fetchall()
            notes = db.execute(
                """SELECT id,source_id,path,title,detail,modified,status,idea_id,managed,ignored
                   FROM knowledge_notes ORDER BY modified DESC,id DESC"""
            )
            return {"sources": [dict(s) for s in sources], "notes": [dict(n) for n in notes]}
