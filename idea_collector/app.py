"""Launch the idea radar, refresh projects or ingest a daily research report."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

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


def make_server(store, port=0):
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
            elif self.path in ("/api/ideas", "/api/sync", "/api/stage"):
                sizes = self.headers.get_all("Content-Length", [])
                if (
                    self.headers.get_content_type() != "application/json"
                    or "Transfer-Encoding" in self.headers
                    or len(sizes) != 1
                    or not sizes[0].isdigit()
                    or not 0 < int(sizes[0]) <= 8192
                ):
                    return self.send(400, {"error": "需要不超过 8 KB 的 JSON 数据"})
                data = json.loads(self.rfile.read(int(sizes[0])).decode())
                if not isinstance(data, dict):
                    raise ValueError("缺少表单数据")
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

    return DashboardServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description="Idea Auto Collector · 灵感收集器")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--db", type=Path, default=DATABASE)
    opt = parser.add_mutually_exclusive_group()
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
        if not 0 <= args.port <= 65535:
            raise ValueError("端口应在 0 到 65535 之间")
        try:
            server = make_server(store, args.port)
        except OSError:
            if not args.open or args.db != DATABASE:
                raise
            # Double-clicking the launcher again should reopen the existing dashboard.
            conn = HTTPConnection("127.0.0.1", args.port, timeout=3)
            try:
                conn.request("GET", "/")
                if (
                    conn.getresponse().read(4096)
                    != (STATIC / "ideas.html").read_bytes()[:4096]
                ):
                    raise ValueError("此端口正被其他服务使用，请换一个端口")
            finally:
                conn.close()
            webbrowser.open(f"http://127.0.0.1:{args.port}/")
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
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
