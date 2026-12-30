"""Run authorized local conversation scans and handle local review requests."""

from __future__ import annotations

import threading
from datetime import date, datetime
from pathlib import Path

from .conversations import ConversationScanner, SourceConfig
from .store import CONVERSATION_PROVIDERS


def _prepare_scan(store, source=None, since=None):
    if source is None:
        providers = set(CONVERSATION_PROVIDERS)
    elif isinstance(source, str):
        providers = {value.strip() for value in source.split(",")}
        if providers.difference(CONVERSATION_PROVIDERS):
            raise ValueError("不支持的对话来源")
    else:
        raise ValueError("请使用逗号分隔的对话来源名称")
    if since is not None:
        try:
            cutoff = date.fromisoformat(since)
            if cutoff.isoformat() != since or cutoff > date.today():
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError("请提供不晚于今天的起始日期 YYYY-MM-DD") from None
    else:
        cutoff = None
    sources = [
        item
        for item in store.conversation_sources()
        if item["provider"] in providers and item["enabled"] and item["consented_at"]
    ]
    if not sources:
        raise ValueError("没有已授权且启用的对话来源")
    run, _ = store.start("对话扫描")
    return run, sources, cutoff


def _in_range(candidate, cutoff):
    timestamp = candidate.get("created_at")
    if not isinstance(timestamp, str):
        return False
    try:
        observed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        return observed.astimezone().date() >= cutoff
    except (ValueError, OverflowError, OSError):
        return False


def _run_scan(store, run, sources, cutoff):
    files = records = added = issues = 0
    for item in sources:
        try:
            # Reject a changed root even if the old path was replaced by a symlink.
            root = Path(store._conversation_path(item["root"]))
            scanner = ConversationScanner(allowed_roots=[root])
            config = SourceConfig(item["provider"], root)
            # A filtered pass must not advance the normal incremental cursor
            # past excluded records, or prevent a subsequent historical scan.
            cursors = {} if cutoff else store.conversation_cursors(item["id"])
            result = scanner.scan([config], cursors)
            files += result.source_files
            records += result.records_seen
            if cutoff:
                eligible = []
                for row in result.candidates:
                    evidence = [
                        entry
                        for entry in row.get("evidence") or [row]
                        if _in_range(entry, cutoff)
                    ]
                    if evidence:
                        eligible.append(dict(row, evidence=evidence))
                result.candidates = eligible
                result.cursors.clear()
            stats = store.save_conversation_scan(item["id"], result)
            added += stats["candidates"]
            issues += stats["issues"]
        except Exception:
            # Decoder and filesystem exceptions can contain private data.
            # Do not publish their text in the shared run log.
            issues += 1
    summary = f"扫描 {files} 个文件，检查 {records} 条记录，新增 {added} 条候选"
    error = f"有 {issues} 项异常，请检查来源目录、文件格式和权限" if issues else None
    store.finish(run, summary, error)
    return {
        "run": run,
        "files": files,
        "records": records,
        "candidates": added,
        "issues": issues,
        "summary": summary,
        "error": error,
    }


def scan_local(store, *, source=None, since=None):
    return _run_scan(store, *_prepare_scan(store, source, since))


def handle_conversations(store, path, data):
    if path == "/api/conversations/scan":
        if set(data) - {"source", "since"}:
            raise ValueError("请求字段无效")
        job = _prepare_scan(store, **data)
        try:
            threading.Thread(target=_run_scan, args=(store, *job), daemon=True).start()
        except RuntimeError:
            store.finish(job[0], "未开始", "未能启动扫描线程")
            return 503, {"error": "未能启动扫描线程"}
        return 202, {"run": job[0]}
    if path == "/api/conversations/sources":
        if set(data) == {"provider", "root", "consented"} and data["consented"] is True:
            source = store.save_conversation_source(data["provider"], data["root"])
        elif set(data) == {"id", "enabled"} and type(data["enabled"]) is bool:
            source = store.set_conversation_source(data["id"], enabled=data["enabled"])
        elif set(data) == {"id", "action"} and data["action"] == "delete":
            store.delete_conversation_source(data["id"])
            return 200, {"id": data["id"]}
        else:
            raise ValueError("请明确授权对话来源")
        return 200, source
    action = data.get("action")
    fields = {"id", "action", "idea_id"} if action == "merge" else {"id", "action"}
    if action == "accept" and "edits" in data:
        if not isinstance(data["edits"], dict):
            raise ValueError("请求字段无效")
        fields.add("edits")
    if set(data) != fields:
        raise ValueError("请求字段无效")
    result = store.review_conversation_candidate(
        data["id"], action, data.get("idea_id"), edits=data.get("edits")
    )
    return 200, result
