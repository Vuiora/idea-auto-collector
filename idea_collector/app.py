"""Launch the idea radar, refresh projects or ingest a daily research report."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import deployment, sandbox
from .github import refresh_project, search_projects
from .paths import STATIC
from .store import DATABASE, Radar


class DashboardServer(ThreadingHTTPServer):
    # Windows otherwise lets two processes listen on the same dashboard port.
    allow_reuse_address = sys.platform != "win32"


ASSETS = {
    "/": ("ideas.html", "text/html"),
    "/prompts.md": ("prompts.md", "text/plain"),
    "/ideas.css": ("ideas.css", "text/css"),
    "/ideas.js": ("ideas.js", "text/javascript"),
    "/radar.svg": ("radar.svg", "image/svg+xml"),
}


def collect(store, job, *, report=None, model=False):
    """Run outside request threads. Each successful fetch is committed individually."""
    run, idea_id = job
    errors, added, matched, updated = [], [], 0, 0
    try:
        if model or report is not None:
            try:
                if model:
                    from .model import discover

                    items = discover(store.brief())
                else:
                    items = json.loads(Path(report).read_text(encoding="utf-8-sig"))
                added = store.add_ai(items)
            except (ValueError, OSError, RuntimeError) as exc:
                errors.append(f"灵感搜集失败：{exc}")
        state = store.state()
        known = [p["full_name"] for p in state["projects"]]
        linked = {i for p in state["projects"] for i in p["ideas"]}
        pending = [
            i
            for i in state["ideas"]
            if (
                i["id"] == idea_id
                if idea_id
                else i["id"] not in linked or i["error"] or i["origin"] != "精选"
            )
        ]
        # Search new ideas immediately. Rotate older queries to stay within the
        # unauthenticated search quota, even when the library has grown.
        pending.sort(key=lambda i: (i["searched"] or "", -i["id"]))
        for idea in pending[:8]:
            try:
                found = search_projects(idea["query"], limit=3)
                store.save_search(idea["id"], found)
                matched += len(found)
            except RuntimeError as exc:
                store.save_search(idea["id"], [], str(exc))
                errors.append(f"{idea['title']}：{exc}")
        if idea_id is None:
            with ThreadPoolExecutor(max_workers=3) as pool:
                futures = {pool.submit(refresh_project, name): name for name in known}
                for future in as_completed(futures):
                    try:
                        store.save_project(future.result())
                        updated += 1
                    except RuntimeError as exc:
                        errors.append(f"{futures[future]}：{exc}")
    except Exception as exc:
        errors.append(f"采集中断（{type(exc).__name__}），请检查数据后重试")
    summary = f"匹配 {matched} 个项目"
    if idea_id is None:
        summary = f"刷新 {updated} 个项目，新增 {len(added)} 条灵感，{summary}"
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
                if self.path == "/api/health":
                    return self.send(200, self.server.identity)
            elif self.path in (
                "/api/ideas",
                "/api/sync",
                "/api/stage",
                "/api/modules",
                "/api/module-comparisons",
                "/api/deploy/plan",
                "/api/deploy/approve",
                "/api/deploy/cancel",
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
                if self.path in ("/api/modules", "/api/module-comparisons"):
                    from .model import analyze_modules

                    if self.headers.get("Origin") != "http://" + host:
                        return self.send(403, {"error": "请从本机看板发起分析"})
                    if not analysis_lock.acquire(blocking=False):
                        return self.send(409, {"error": "已有分析正在进行"})
                    try:
                        result = analyze_modules(data, store.state()["projects"])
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
                if self.path == "/api/stage":
                    if set(data) != {"kind", "id", "stage"}:
                        raise ValueError("请求字段无效")
                    result = store.set_stage(data["kind"], data["id"], data["stage"])
                    return self.send(200, result)
                if self.path == "/api/ideas":
                    job = store.start("录入灵感", manual=data)
                elif not data:
                    job = store.start("更新项目")
                elif set(data) in ({"id"}, {"id", "query"}) and type(data["id"]) is int:
                    job = store.start(
                        "重新检索", idea_id=data["id"], query=data.get("query")
                    )
                else:
                    raise ValueError("请求字段无效")
                threading.Thread(target=collect, args=(store, job), daemon=True).start()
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
    opt.add_argument("--sync", action="store_true", help="更新项目与匹配结果")
    opt.add_argument(
        "--import-report", type=Path, help="导入大模型每日 JSON 并更新项目"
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
        store = Radar(args.db)
        if args.schedule_note is not None:
            store.schedule(args.schedule_note)
            return
        if args.brief:
            print(json.dumps(store.brief(), ensure_ascii=False))
            return
        if args.daily or args.sync or args.import_report is not None:
            label = "项目同步" if args.sync else "每日搜集"
            outcome = collect(
                store, store.start(label), report=args.import_report, model=args.daily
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
