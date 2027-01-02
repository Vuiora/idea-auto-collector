"""Launch the dashboard, sync public projects and papers, or ingest a report."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import deployment, sandbox
from .github import project_network, refresh_project, search_projects
from .knowledge import Knowledge
from .literature import CrossrefUnavailable, refresh_paper, search_papers
from .locales import LANGUAGES, require_language
from .paths import STATIC
from .store import DATABASE, LOCAL_ORIGINS, Radar, suggest_keywords


class DashboardServer(ThreadingHTTPServer):
    # Windows otherwise lets two processes listen on the same dashboard port.
    allow_reuse_address = sys.platform != "win32"
    # Scope a key entered in the UI to this server, never to child processes.
    router_key: str | None = None
    knowledge: Knowledge | None = None

    def service_actions(self):
        super().service_actions()
        if self.knowledge:
            self.knowledge.tick()

    def server_close(self):
        self.router_key = None
        if self.knowledge:
            self.knowledge.stopped.set()
        super().server_close()


ASSETS = {
    "/": ("ideas.html", "text/html"),
    "/prompts.md": ("prompts.md", "text/plain"),
    "/ideas.css": ("ideas.css", "text/css"),
    "/i18n.js": ("i18n.js", "text/javascript"),
    "/guide-locales.js": ("guide-locales.js", "text/javascript"),
    "/usage.css": ("usage.css", "text/css"),
    "/usage.js": ("usage.js", "text/javascript"),
    "/usage.html": ("usage.html", "text/html"),
    "/driver.css": ("driver.css", "text/css"),
    "/ideas.js": ("ideas.js", "text/javascript"),
    "/knowledge.js": ("knowledge.js", "text/javascript"),
    "/knowledge.css": ("knowledge.css", "text/css"),
    "/agentero.mjs": ("agentero.mjs", "text/javascript"),
    "/driver.mjs": ("driver.mjs", "text/javascript"),
    "/radar.svg": ("radar.svg", "image/svg+xml"),
    "/brand.svg": ("brand.svg", "image/svg+xml"),
}


def check_rounds(rounds):
    if type(rounds) is not int or not 1 <= rounds <= 10:
        raise ValueError("搜集轮数应在 1 到 10 之间")


def collect(
    store, job, *, report=None, model=False, rounds=1, manual=False, language="zh",
    source="all", router_key=None,
):
    """Run outside request threads. Each successful fetch is committed individually."""
    run, idea_id = job
    errors, added = [], []
    matched, paper_matches = set(), set()
    unranked = set()
    updated = paper_updates = completed = 0

    paper_outage = False
    deferred_papers = 0

    def match(ideas, papers):
        nonlocal paper_outage, deferred_papers
        # Each source writes its own status. A failed lookup preserves all previous links.
        if papers:
            search, save, hits, key = search_papers, store.save_paper_search, paper_matches, "doi"
        else:
            search, save, hits, key = search_projects, store.save_search, matched, "full_name"
        for idea in ideas:
            if papers and paper_outage:
                # An unattempted lookup keeps its previous status and queue position.
                deferred_papers += 1
                continue
            try:
                found = search(idea["query"], limit=3)
                if not save(idea["id"], found, query=idea["query"]):
                    # The user changed the terms while the lookup was in flight.
                    continue
                if found and not any("similarity" in item for item in found):
                    unranked.add("Crossref" if papers else "GitHub")
                hits.update(p[key].casefold() for p in found)
            except (RuntimeError, ValueError, OSError, HTTPException) as exc:
                message = str(exc)[:500]
                if isinstance(exc, CrossrefUnavailable):
                    paper_outage = True
                if not save(idea["id"], [], message, query=idea["query"]):
                    if isinstance(exc, CrossrefUnavailable):
                        errors.append(f"Crossref：{message}")
                    continue
                title = f"#{idea['id']}" if idea["origin"] in LOCAL_ORIGINS else idea["title"]
                errors.append(f"{'Crossref' if papers else 'GitHub'} · {title}：{message}")

    def sync_projects(ideas, refresh):
        nonlocal updated
        match(ideas, False)
        if not refresh or not state["projects"]:
            return
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = {
                pool.submit(refresh_project, p["full_name"]): p["full_name"]
                for p in state["projects"]
            }
            for future in as_completed(futures):
                try:
                    store.save_project(future.result())
                    updated += 1
                except (RuntimeError, ValueError, OSError, HTTPException) as exc:
                    errors.append(f"{futures[future]}：{exc}")

    def sync_papers(ideas, refresh):
        nonlocal paper_updates
        match(ideas, True)
        if not refresh or paper_outage:
            return
        # Rotate a large backlog oldest-first and leave room before the run expires.
        deadline = time.monotonic() + 600
        for paper in sorted(state["papers"], key=lambda p: p["checked_at"]):
            if time.monotonic() >= deadline:
                errors.append("文献刷新已达时限，剩余文献将在下次同步时继续")
                break
            doi = paper["doi"]
            try:
                store.save_paper(refresh_paper(doi))
                paper_updates += 1
            except (RuntimeError, ValueError, OSError, HTTPException) as exc:
                errors.append(f"Crossref · {doi}：{exc}")
                if isinstance(exc, CrossrefUnavailable):
                    break

    def match_batches(project_ideas, paper_ideas, *, refresh=False):
        # Both workers commit independently, including while the other is waiting on I/O.
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = []
            if source != "papers":
                jobs.append(pool.submit(sync_projects, project_ideas, refresh))
            jobs.append(pool.submit(sync_papers, paper_ideas, refresh))
            for job in jobs:
                job.result()

    try:
        if report is not None:
            try:
                items = json.loads(Path(report).read_text(encoding="utf-8-sig"))
                added = store.add_ai(items)
            except (ValueError, OSError, RuntimeError) as exc:
                errors.append(f"灵感搜集失败：{exc}")
        # Keep the original backlog separate from ideas matched during this job.
        state = store.state()
        skip = store.claimed_search_ideas(run) if idea_id is None else set()
        if model:
            from .model import discover

            check_rounds(rounds)
            for turn in range(1, rounds + 1):
                label = f"第 {turn}/{rounds} 轮"
                store.progress(run, f"{label} · 联网搜集，已新增 {len(added)} 条灵感")
                brief = store.brief()
                brief["language"] = language
                if rounds > 1:
                    brief["round"] = turn
                try:
                    items = discover(brief, manual=manual, router_key=router_key)
                    ids = store.add_ai(items)
                except (ValueError, OSError, RuntimeError) as exc:
                    errors.append(f"{label}搜集失败：{exc}")
                    continue
                completed += 1
                added.extend(ids)
                if ids:
                    store.progress(run, f"{label} · 匹配 {len(ids)} 条新灵感")
                    new = [i for i in store.state()["ideas"] if i["id"] in ids]
                    match_batches(new, new)
            store.progress(run, f"已完成 {completed}/{rounds} 轮，正在更新项目和文献")
            # Don't replay an old query after a user search during discovery.
            skip.update(store.claimed_search_ideas(run))

        def pending(papers):
            if idea_id is not None:
                return [i for i in state["ideas"] if i["id"] == idea_id and i["query"]]
            records = state["papers" if papers else "projects"]
            linked = {i for p in records for i in p["ideas"]}
            prefix = "paper_" if papers else ""
            eligible = [
                i for i in state["ideas"]
                if i["id"] not in skip and i["origin"] not in LOCAL_ORIGINS
                and (i["origin"] != "精选" or i["id"] not in linked or i[prefix + "error"])
            ]
            # Prioritize newly imported reports, then rotate each source independently.
            eligible.sort(key=lambda i: (i["id"] not in added, i[prefix + "searched"] or "", -i["id"]))
            return eligible[:max(0, 8 - len(added)) if model else 8]

        match_batches(pending(False), pending(True), refresh=idea_id is None)
    except ValueError as exc:
        errors.append(str(exc))
    except Exception as exc:
        errors.append(f"采集中断（{type(exc).__name__}），请检查数据后重试")
    summary = "" if source == "papers" else f"匹配 {len(matched)} 个项目，"
    summary += f"匹配 {len(paper_matches)} 篇文献"
    if idea_id is None:
        rounds_text = ""
        if model:
            count = str(completed) if completed == rounds else f"{completed}/{rounds}"
            rounds_text = f"完成 {count} 轮，"
        refresh = f"刷新 {paper_updates} 篇文献，"
        if source != "papers":
            refresh = f"刷新 {updated} 个项目，新增 {len(added)} 条灵感，" + refresh
        summary = rounds_text + refresh + summary
    if deferred_papers:
        summary += f" · 暂缓 {deferred_papers} 次文献检索"
    if unranked:
        summary += f" · {' / '.join(sorted(unranked))} 未使用 RepoSim4Py，保留原排序"
    error = "；".join(errors[:3])
    if len(errors) > 3:
        error += f"（共 {len(errors)} 项异常）"
    store.finish(run, summary, error or None)
    return {"summary": summary, "error": error or None}


def run_deployment_batch(store, batch_id, cancel=None):
    """Re-plan each wave with current headroom. Never dispatch unapproved work."""
    if not store.start_deployment(batch_id):
        return
    cancel = cancel or threading.Event()

    def run_one(item):
        if cancel.is_set():
            return
        store.save_deployment_item(item["id"], "running", "正在下载并验证固定版本")
        try:
            status, detail = sandbox.deploy(item, cancel)
        except RuntimeError as exc:
            status, detail = "failed", str(exc)
        except Exception as exc:
            status, detail = "failed", f"部署失败（{type(exc).__name__}）"
        store.save_deployment_item(item["id"], status, detail)

    try:
        batch = store.deployment(batch_id)
        held = set(batch["plan"].get("held", []))
        pending = {
            f"deploy-{i}": dict(item, task_id=f"deploy-{i}")
            for i, item in enumerate(batch["items"], 1)
        }

        def skip_held(keys):
            for key in keys:
                if key in pending:
                    store.save_deployment_item(
                        pending.pop(key)["id"], "skipped", "swarm-it 暂缓该任务"
                    )

        skip_held(held)
        # Retain IDs across replans so predecessor and hold decisions cannot
        # accidentally migrate to a different repository.
        while pending and not cancel.is_set():
            reason = sandbox.check_engine()
            if reason:
                raise RuntimeError(reason)
            current = deployment.make_swarm_plan(list(pending.values()), preview=False)
            skip_held(current["held"])
            if not pending:
                break
            tasks = current["execution_plan"]
            if not tasks:
                raise RuntimeError("swarm-it 暂缓剩余任务，请检查内存、CPU 和磁盘余量")
            first = min((t["wave"], t["subwave"]) for t in tasks)
            ready = [
                pending[t["id"]]
                for t in tasks
                if (t["wave"], t["subwave"]) == first and not t["after"]
            ][:4]
            if not ready:
                raise RuntimeError("swarm-it 依赖尚未满足，未继续部署")
            with ThreadPoolExecutor(max_workers=len(ready)) as pool:
                list(pool.map(run_one, ready))
            for item in ready:
                pending.pop(item["task_id"])
        if cancel.is_set():
            store.finish_deployment(batch_id, "已取消", error="已停止后续部署")
            return
        items = store.deployment(batch_id)["items"]
        passed = sum(r["status"] == "passed" for r in items)
        failed = sum(r["status"] == "failed" for r in items)
        skipped = len(items) - passed - failed
        status = "有失败" if failed else "有跳过" if skipped else "已完成"
        store.finish_deployment(
            batch_id, status, f"通过 {passed} 个，失败 {failed} 个，跳过 {skipped} 个"
        )
    except RuntimeError as exc:
        store.finish_deployment(batch_id, "已暂停", error=str(exc))
    except Exception as exc:
        store.finish_deployment(
            batch_id, "失败", error=f"批量验证中断（{type(exc).__name__}）"
        )


def make_server(store, port=0, *, fallback=False, instance=None):
    analysis_lock = threading.Lock()
    network_slots = threading.BoundedSemaphore(2)
    deploy_lock = threading.Lock()
    stops = {}

    def execute(batch_id, cancel):
        try:
            run_deployment_batch(store, batch_id, cancel)
        finally:
            with deploy_lock:
                stops.pop(batch_id, None)

    class Handler(BaseHTTPRequestHandler):
        timeout = 10

        def log_request(self, *args):
            pass

        def send(self, code, data, mime="application/json"):
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' https://avatars.githubusercontent.com; "
                "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
            )
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def route(self):
            host = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get_all("Host") != [host] or self.headers.get_all(
                "Origin", []
            ) not in ([], ["http://" + host]):
                return self.send(403, {"error": "仅支持本机同源访问"})
            if self.command != "POST":
                if self.path in ASSETS:
                    name, mime = ASSETS[self.path]
                    return self.send(200, (STATIC / name).read_bytes(), mime)
                if self.path == "/api/state":
                    return self.send(200, store.state())
                if self.path == "/api/state/assistant":
                    return self.send(200, store.assistant_state())
                if self.path == "/api/paper-references":
                    return self.send(200, store.paper_references())
                if self.path == "/api/health":
                    return self.send(200, self.server.identity)
                if self.path == "/api/model-config":
                    from .model import public_model_config

                    return self.send(200, public_model_config(self.server.router_key))
                if self.path == "/api/reposim":
                    from .reposim import configured

                    return self.send(200, {"configured": configured()})
                if self.path in ("/api/conversations", "/api/conversations/board"):
                    from .conversations.reports import board_key

                    key = board_key(store.path)
                    if self.path == "/api/conversations/board":
                        return self.send(200, {"board": key})
                    return self.send(200, dict(store.conversation_state(), board=key))
            elif self.path in (
                "/api/keywords",
                "/api/ideas",
                "/api/sync",
                "/api/collect",
                "/api/stage",
                "/api/modules",
                "/api/module-comparisons",
                "/api/deploy/plan",
                "/api/deploy/approve",
                "/api/deploy/cancel",
                "/api/conversations/scan",
                "/api/conversations/sources",
                "/api/conversations/candidates",
                "/api/knowledge",
                "/api/model-config",
                "/api/project-network",
            ):
                limit = (
                    32768 if self.path in ("/api/modules", "/api/module-comparisons", "/api/deploy/plan") else 8192
                )
                sizes = self.headers.get_all("Content-Length", [])
                if (
                    self.headers.get_content_type() != "application/json"
                    or "Transfer-Encoding" in self.headers
                    or len(sizes) != 1
                    or not sizes[0].isdigit()
                    or not 0 < int(sizes[0]) <= limit
                ):
                    return self.send(
                        400, {"error": f"需要不超过 {limit // 1024} KB 的 JSON 数据"}
                    )
                data = json.loads(self.rfile.read(int(sizes[0])).decode())
                if not isinstance(data, dict):
                    raise ValueError("缺少表单数据")
                if self.path == "/api/keywords":
                    return self.send(200, suggest_keywords(data))
                if self.path == "/api/knowledge":
                    if self.headers.get("Origin") != "http://" + host:
                        return self.send(403, {"error": "仅支持本机同源访问"})
                    return self.send(200, self.server.knowledge.request(data))
                if self.path == "/api/model-config":
                    if self.headers.get("Origin") != "http://" + host:
                        return self.send(403, {"error": "仅支持本机同源访问"})
                    from .model import public_model_config, validate_openrouter_key

                    if data == {"action": "clear"}:
                        key = None
                    elif set(data) == {"provider", "key"} and data["provider"] == "OpenRouter":
                        key = validate_openrouter_key(data["key"])
                    else:
                        raise ValueError("请求字段无效")
                    self.server.router_key = key
                    return self.send(200, public_model_config(key))
                if self.path == "/api/project-network":
                    if self.headers.get("Origin") != "http://" + host:
                        return self.send(403, {"error": "请从本机看板发起分析"})
                    refresh = data.get("refresh", False)
                    if set(data) - {"project", "refresh"} or type(refresh) is not bool:
                        raise ValueError("请求字段无效")
                    name, cached = store.project_snapshot(data.get("project"))
                    if cached and not refresh:
                        stamp = datetime.fromisoformat(cached["fetched_at"])
                        ttl = timedelta(minutes=10) if cached["errors"] else timedelta(hours=6)
                        if datetime.now(timezone.utc) - stamp < ttl:
                            return self.send(200, cached)
                    if not network_slots.acquire(blocking=False):
                        return self.send(409, {"error": "已有分析正在进行"})
                    try:
                        graph = project_network(name)
                        store.save_project_snapshot(name, graph)
                    except RuntimeError as exc:
                        if cached:
                            return self.send(200, dict(cached, stale=str(exc)))
                        return self.send(502, {"error": str(exc)})
                    finally:
                        network_slots.release()
                    return self.send(200, graph)
                if self.path.startswith("/api/conversations/"):
                    if self.headers.get("Origin") != "http://" + host:
                        return self.send(403, {"error": "请从本机看板操作对话候选"})
                    from .conversation_jobs import handle_conversations

                    status, result = handle_conversations(store, self.path, data)
                    return self.send(status, result)
                if self.path in ("/api/modules", "/api/module-comparisons"):
                    from .model import analyze_modules

                    if self.headers.get("Origin") != "http://" + host:
                        return self.send(403, {"error": "请从本机看板发起分析"})
                    if not analysis_lock.acquire(blocking=False):
                        return self.send(409, {"error": "已有分析正在进行"})
                    try:
                        collection = "papers" if data.get("kind") == "paper" else "projects"
                        result = analyze_modules(
                            data, store.state()[collection], router_key=self.server.router_key
                        )
                    except RuntimeError as exc:
                        return self.send(502, {"error": str(exc)})
                    finally:
                        analysis_lock.release()
                    return self.send(200, result)
                if self.path.startswith("/api/deploy/"):
                    if self.headers.get("Origin") != "http://" + host:
                        return self.send(403, {"error": "请从本机看板操作部署"})
                    if not deploy_lock.acquire(blocking=False):
                        return self.send(
                            409, {"error": "正在处理其他部署操作，请稍后重试"}
                        )
                    try:
                        if self.path == "/api/deploy/plan":
                            if set(data) != {"projects"}:
                                raise ValueError("部署预览只接受已收录的项目名")
                            items = store.deployment_candidates(data["projects"])
                            plan = deployment.make_swarm_plan(items)
                            plan["engine_error"] = sandbox.check_engine()
                            plan["images"] = {
                                i["profile"]: sandbox.IMAGES[i["profile"]]
                                for i in items
                            }
                            result = store.deployment_plan(
                                data["projects"], plan, candidates=items
                            )
                        else:
                            batch_id = data.get("id")
                            if type(batch_id) is not int or not 1 <= batch_id < 2**63:
                                raise ValueError("部署编号无效")
                            if self.path == "/api/deploy/cancel":
                                if set(data) != {"id"} or batch_id not in stops:
                                    raise ValueError("没有正在执行的批次")
                                stops[batch_id].set()
                                return self.send(202, {"id": batch_id})
                            if (
                                set(data) != {"id", "confirmation"}
                                or data["confirmation"] != "批准部署"
                            ):
                                raise ValueError("请输入“批准部署”以确认")
                            batch = store.deployment(batch_id)
                            if not batch or batch["status"] != "待批准" or stops:
                                raise ValueError("计划已处理或有批次正在运行")
                            expected = store.deployment_candidates(
                                [i["full_name"] for i in batch["items"]]
                            )
                            if any(
                                any(row[k] != v for k, v in pin.items())
                                for row, pin in zip(batch["items"], expected)
                            ):
                                raise ValueError("项目版本已变化，请重新生成排程")
                            if (
                                batch["plan"].get("engine_error")
                                or not batch["plan"]["execution_plan"]
                            ):
                                raise ValueError("环境检查未通过，请重新生成排程")
                            result = store.approve_deployment(
                                batch_id, data["confirmation"]
                            )
                            cancel = stops[batch_id] = threading.Event()
                            try:
                                threading.Thread(
                                    target=execute, args=(batch_id, cancel), daemon=True
                                ).start()
                            except RuntimeError:
                                stops.pop(batch_id)
                                store.finish_deployment(
                                    batch_id, "失败", error="未能启动部署线程"
                                )
                                raise RuntimeError("未能启动部署线程") from None
                        return self.send(202, result)
                    except ValueError as exc:
                        return self.send(400, {"error": str(exc)})
                    except RuntimeError as exc:
                        return self.send(503, {"error": str(exc)})
                    finally:
                        deploy_lock.release()
                if self.path == "/api/collect":
                    if self.headers.get("Origin") != "http://" + host:
                        return self.send(403, {"error": "请从本机看板发起搜集"})
                    if set(data) - {"rounds", "language"} or type(data.get("rounds")) is not int:
                        raise ValueError("请填写搜集轮数")
                    language = data.get("language", "zh")
                    require_language(language)
                    rounds = data["rounds"]
                    check_rounds(rounds)
                    job = store.start("手动搜集")
                    try:
                        threading.Thread(
                            target=collect,
                            args=(store, job),
                            kwargs=dict(
                                model=True, rounds=rounds, manual=True,
                                language=language, router_key=self.server.router_key,
                            ),
                            daemon=True,
                        ).start()
                    except RuntimeError:
                        store.finish(job[0], "未开始", "未能启动搜集线程")
                        return self.send(503, {"error": "未能启动搜集线程"})
                    return self.send(202, {"run": job[0], "idea": None, "rounds": rounds})
                if self.path == "/api/stage":
                    if set(data) != {"kind", "id", "stage"}:
                        raise ValueError("请求字段无效")
                    result = store.set_stage(data["kind"], data["id"], data["stage"])
                    return self.send(200, result)
                source = "all"
                if self.path == "/api/ideas":
                    job = store.start("录入灵感", manual=data)
                elif data.get("source") == "papers" and set(data) in (
                    {"source"}, {"source", "id"}
                ):
                    if "id" in data and type(data["id"]) is not int:
                        raise ValueError("请求字段无效")
                    source = "papers"
                    job = store.start("更新文献", idea_id=data.get("id"))
                elif not data:
                    job = store.start("更新项目和文献")
                elif set(data) in ({"id"}, {"id", "query"}) and type(data["id"]) is int:
                    job = store.start(
                        "重新检索", idea_id=data["id"], query=data.get("query")
                    )
                else:
                    raise ValueError("请求字段无效")
                try:
                    threading.Thread(
                        target=collect, args=(store, job), kwargs={"source": source}, daemon=True
                    ).start()
                except RuntimeError:
                    store.finish(job[0], "未开始", "未能启动搜集线程")
                    return self.send(503, {"error": "未能启动搜集线程"})
                return self.send(202, {"run": job[0], "idea": job[1]})
            self.send(404, {"error": "无此入口"})

        def do_GET(self):
            try:
                self.route()
            except (json.JSONDecodeError, UnicodeError, RecursionError):
                self.send(400, {"error": "无法读取表单数据"})
            except ValueError as exc:
                self.send(400, {"error": str(exc)})
            except (OSError, sqlite3.Error):
                self.send(503, {"error": "本机服务暂不可用"})

        do_HEAD = do_POST = do_GET

    server = deployment.bind(
        store,
        lambda number: DashboardServer(("127.0.0.1", number), Handler),
        port,
        fallback=fallback,
        instance=instance,
    )
    store.interrupt_deployments()
    server.knowledge = Knowledge(store)
    return server


def main():
    parser = argparse.ArgumentParser(description="Idea Auto Collector · 灵感收集器")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--db", type=Path, default=DATABASE)
    opt = parser.add_mutually_exclusive_group()
    opt.add_argument(
        "--ensure",
        action="store_true",
        help="Start or reuse a verified dashboard and print JSON",
    )
    opt.add_argument("--serve-instance", help=argparse.SUPPRESS)
    opt.add_argument("--open", action="store_true", help="启动并用默认浏览器打开雷达")
    opt.add_argument("--brief", action="store_true", help="导出选题范围和近期进展")
    opt.add_argument("--sync", action="store_true", help="更新项目、文献与匹配结果")
    opt.add_argument("--rank-existing", action="store_true", help="仅在本机补算已收录项目和文献缺少的检索相似度")
    opt.add_argument(
        "--scan-local", action="store_true", help="仅扫描已授权的本地对话来源"
    )
    opt.add_argument(
        "--import-conversations",
        nargs=2,
        metavar=("CLIENT", "REPORT"),
        help="将客户端提炼的对话灵感导入待审核列表，REPORT 为 UTF-8 JSON 文件或 -（标准输入）",
    )
    parser.add_argument(
        "--expect-board", help="校验客户端任务的目标工作台，防止写入错误的数据库"
    )
    opt.add_argument(
        "--add-source", nargs=2, metavar=("PROVIDER", "ROOT"),
        help="授权并启用本地对话来源，提供客户端名及目录的绝对路径",
    )
    parser.add_argument("--source", help="仅扫描这些已授权的来源，多个名称用逗号分隔")
    parser.add_argument("--since", help="仅扫描此日期起的有时间戳的对话，格式为 YYYY-MM-DD")
    opt.add_argument(
        "--collect", action="store_true", help="手动进行联网灵感搜集"
    )
    parser.add_argument(
        "--rounds", type=int, help="模型搜集轮数，范围为 1 到 10"
    )
    parser.add_argument(
        "--language", choices=LANGUAGES,
        help="Output language for --collect or --daily (default zh)",
    )
    opt.add_argument(
        "--import-report", type=Path, help="导入大模型每日 JSON 并更新项目和文献"
    )
    opt.add_argument(
        "--daily",
        action="store_true",
        help="通过 OpenAI 或 OpenRouter 联网搜集并更新一次",
    )
    opt.add_argument("--schedule-note", help="记录已在外部配置的任务时间，供页面展示")
    args = parser.parse_args()
    try:
        if not 0 <= args.port <= 65535:
            raise ValueError("端口应在 0 到 65535 之间")
        if (args.source is not None or args.since is not None) and not args.scan_local:
            raise ValueError("--source 和 --since 仅用于 --scan-local")
        if args.rounds is not None:
            if not (args.collect or args.daily):
                raise ValueError("--rounds 仅用于 --collect 或 --daily")
            check_rounds(args.rounds)
        if args.language is not None and not (args.collect or args.daily):
            raise ValueError("--language 仅用于 --collect 或 --daily")
        if args.expect_board is not None:
            from .conversations.reports import board_key

            if not (args.import_conversations or args.scan_local):
                raise ValueError("--expect-board 仅用于对话任务")
            if not args.db.is_file() or board_key(args.db) != args.expect_board:
                raise ValueError("目标工作台不匹配，请检查工作目录和 --db")
        if args.import_conversations:
            from .conversations.reports import import_candidates

            result = import_candidates(args.db, *args.import_conversations)
            print(json.dumps(result, ensure_ascii=False))
            return 0
        store = Radar(args.db)
        if args.rank_existing:
            from .association import score_saved

            print(json.dumps(store.fill_missing_similarities(score_saved)))
            return
        if args.add_source:
            source = store.save_conversation_source(*args.add_source)
            print(json.dumps({"id": source["id"], "provider": source["provider"]}))
            return
        if args.scan_local:
            from .conversation_jobs import scan_local

            result = scan_local(store, source=args.source, since=args.since)
            print(json.dumps(result, ensure_ascii=False))
            return int(bool(result["error"]))
        if args.schedule_note is not None:
            store.schedule(args.schedule_note)
            return
        if args.brief:
            print(json.dumps(store.brief(), ensure_ascii=False))
            return
        if args.collect or args.daily or args.sync or args.import_report is not None:
            label = "更新项目和文献" if args.sync else "手动搜集" if args.collect else "每日搜集"
            outcome = collect(
                store,
                store.start(label),
                report=args.import_report,
                model=args.collect or args.daily,
                rounds=args.rounds or 1,
                manual=args.collect,
                language=args.language or "zh",
            )
            print(json.dumps(outcome, ensure_ascii=False))
            return int(bool(outcome["error"]))
        if args.ensure:
            print(json.dumps(deployment.ensure(store, args.port)))
            return
        try:
            server = make_server(
                store,
                args.port,
                fallback=args.open or bool(args.serve_instance),
                instance=args.serve_instance,
            )
        except deployment.AlreadyRunning as exc:
            if args.serve_instance:
                return
            if not args.open:
                parser.error(str(exc))
            webbrowser.open(deployment.verify(exc.info)["url"])
            return
        with server:
            url = f"http://127.0.0.1:{server.server_port}/"
            print(f"Idea Auto Collector · 灵感收集器 {url}", flush=True)
            if args.open:
                threading.Thread(
                    target=webbrowser.open, args=(url,), daemon=True
                ).start()
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError, RuntimeError, OSError, HTTPException, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
