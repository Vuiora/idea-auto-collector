"""Start or reuse a verified loopback dashboard for exactly one SQLite file."""

from __future__ import annotations

import errno
import json
import os
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from uuid import uuid4

from .paths import STATIC


def _swarm_script():
    candidates = []
    if os.getenv("SWARM_IT_SCRIPT"):
        candidates.append(os.getenv("SWARM_IT_SCRIPT"))
    candidates.extend(
        [
            os.path.expanduser("~/.codex/skills/swarm-it/scripts/swarm_it.py"),
            os.path.expanduser("~/.claude/skills/swarm-it/scripts/swarm_it.py"),
            os.path.expanduser("~/.gemini/skills/swarm-it/scripts/swarm_it.py"),
        ]
    )
    return next((path for path in candidates if path and os.path.isfile(path)), None)


def make_swarm_plan(items, *, preview=True):
    """Send anonymous local task IDs only. Respect deferral even within a wave."""
    script = _swarm_script()
    if not script:
        raise RuntimeError(
            "未找到 swarm-it，请安装 B1lli/swarm-it 或设置 SWARM_IT_SCRIPT"
        )
    tasks = [
        dict(
            id=item.get("task_id", f"deploy-{i}"),
            tier="T3",
            category="micro_qa",
            workload_class="heavy_build",
            ev=5,
            goal_alignment=1,
            p50_min=0.5,
            p90_min=2.5,
            gates_mounted=True,
            write_scope=[f"container-{i}/"],
        )
        for i, item in enumerate(items, 1)
    ]
    try:
        with tempfile.TemporaryDirectory(prefix="collector-plan-") as work:
            with open(os.path.join(work, "tasks.json"), "w", encoding="utf-8") as fp:
                json.dump({"tasks": tasks}, fp)
            result = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-B",
                    os.path.abspath(script),
                    "plan",
                    "--tasks",
                    "tasks.json",
                    "--mode",
                    "speed",
                    "--endless-quota",
                    "--auto-capacity",
                    "--format",
                    "json",
                    *(["--dry-run"] if preview else []),
                ],
                cwd=work,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=20,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return _schedule(json.loads(result.stdout), {t["id"] for t in tasks})
    except (
        OSError,
        subprocess.SubprocessError,
        KeyError,
        TypeError,
        AttributeError,
        ValueError,
    ):
        raise RuntimeError("swarm-it 排程失败，请检查本机安装与版本") from None


def _schedule(plan, ids):
    if plan["schema_version"] != "swarm-it.plan.v1":
        raise ValueError
    held = {t["id"] for t in plan["hold_list"]}
    deferred = {
        t["task"]
        for t in plan.get("missed_parallelism", {}).get("items", [])
        if t.get("kind") == "host_capacity_deferred"
    }
    pressure = plan["host_capacity"]["pressure_level"]
    booked = set()
    entries = []
    for task in plan["execution_plan"]:
        key = task["id"]
        if key not in ids or key in booked:
            raise ValueError
        booked.add(key)
        if (
            key in held
            or key in deferred
            or task["bucket"] not in ("P0-BURST", "P1-WAVE", "P2-FILLER")
            or task.get("window_fit") != "FIT"
            or any("deferred_by_host_capacity" in v for v in task["conflict_notes"])
        ):
            continue
        wave, sub = task["wave"], task["subwave"]
        if type(wave) is not int or type(sub) is not int or min(wave, sub) < 0:
            raise ValueError
        entries.append(
            dict(
                id=key,
                wave=wave,
                subwave=sub,
                after=task.get("serialized_after", []) + task.get("depends_on", []),
            )
        )
    if pressure == "critical":
        entries = []
    # Tasks can arrive out of dependency order. Keep only chains reachable
    # from runnable roots, preserving the planner's order and wave metadata.
    runnable = set()
    while True:
        previous = len(runnable)
        for entry in entries:
            if runnable.issuperset(entry["after"]):
                runnable.add(entry["id"])
        if len(runnable) == previous:
            break
    entries = [entry for entry in entries if entry["id"] in runnable]
    return dict(
        execution_plan=entries,
        pressure=pressure,
        held=sorted(held),
        total=len(ids),
        deferred=len(ids) - len(entries),
    )


def _get(port, path, timeout=3):
    with closing(HTTPConnection("127.0.0.1", port, timeout=timeout)) as conn:
        conn.request("GET", path)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"{path} returned HTTP {response.status}")
        return response.read()


def _live(db, path):
    row = db.execute("SELECT value FROM config WHERE key='listener'").fetchone()
    if not row:
        return None
    try:
        info = json.loads(row[0])
        if info["database"] != os.path.normcase(str(path.resolve())):
            return None  # A copied database may still point to the original service.
        port = info["port"]
        if type(port) is not int or not 1 <= port <= 65535:
            return None
        health = json.loads(_get(port, "/api/health", timeout=1))
        if health == {"pid": info["pid"], "instance": info["instance"]}:
            return info
    except (KeyError, TypeError, ValueError, OSError, HTTPException):
        pass  # A stale record after a crash is safe to replace.
    return None


def bind(store, factory, port, *, fallback, instance):
    # Serialize competing launches. Health checks must never wait on this DB lock.
    server = None
    try:
        with store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            live = _live(db, store.path)
            if live:
                raise AlreadyRunning(live)
            try:
                server = factory(port)
            except OSError as exc:
                if (
                    not fallback
                    or not port
                    or exc.errno not in (errno.EADDRINUSE, errno.EACCES, 10048, 10013)
                ):
                    raise
                server = factory(0)
            server.identity = {"pid": os.getpid(), "instance": instance or uuid4().hex}
            info = dict(
                server.identity,
                port=server.server_port,
                database=os.path.normcase(str(store.path.resolve())),
            )
            db.execute(
                "INSERT OR REPLACE INTO config VALUES('listener',?)",
                (json.dumps(info),),
            )
        return server
    except BaseException:
        if server is not None:
            server.server_close()
        raise


class AlreadyRunning(Exception):
    def __init__(self, info):
        self.info = info
        super().__init__(f"Already running at http://127.0.0.1:{info['port']}/")


def verify(info, *, strict_assets=True):
    """Verify a local dashboard and return the data needed by a client.

    Desktop launches can encounter a dashboard left behind by an older build.
    Its API and state are still safe to reuse, while byte-for-byte static asset
    checks would incorrectly turn that normal upgrade case into a crash.  Keep
    the strict check for deployment and CLI verification, and let desktop
    callers opt into compatibility mode.
    """
    port = info["port"]
    if strict_assets:
        for asset in (
            "ideas.html", "prompts.md", "ideas.css", "i18n.js", "guide-locales.js",
            "usage.css", "usage.js", "usage.html",
            "driver.css", "ideas.js", "knowledge.js", "knowledge.css",
            "agentero.mjs", "driver.mjs", "radar.svg",
        ):
            path = "/" if asset == "ideas.html" else "/" + asset
            expected = (STATIC / asset).read_bytes()
            if not expected or _get(port, path) != expected:
                raise ValueError(f"Dashboard file mismatch at {path}")
    health = json.loads(_get(port, "/api/health"))
    if health != {"pid": info["pid"], "instance": info["instance"]}:
        raise ValueError("Dashboard identity changed during verification")
    state = json.loads(_get(port, "/api/state", timeout=10))
    if not isinstance(state, dict) or not all(
        isinstance(state.get(key), list)
        for key in ("ideas", "projects", "runs", "categories", "stages")
    ):
        raise ValueError("Invalid collector state")
    return {
        "url": f"http://127.0.0.1:{port}/",
        "pid": info["pid"],
        "instance": info["instance"],
        "ideas": len(state["ideas"]),
        "projects": len(state["projects"]),
    }


def ensure(store, port):
    """Return only after the selected collection is ready to use."""
    with store.connect() as db:
        info = _live(db, store.path)
    database = str(store.path.resolve())
    command = [
        sys.executable,
        "-X",
        "utf8",
        "-m",
        "idea_collector",
        "--db",
        database,
        "--port",
        str(port),
    ]
    instance = uuid4().hex
    child = None
    try:
        if not info:
            child = subprocess.Popen(
                [*command, "--serve-instance", instance],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=os.name != "nt",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            deadline = time.monotonic() + 20
            while not info:
                with store.connect() as db:
                    info = _live(db, store.path)
                if info:
                    break
                if child.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(
                        "Dashboard did not start. Run the foreground command for diagnostics."
                    )
                time.sleep(0.04)
        return dict(
            verify(info),
            database=database,
            reused=info["instance"] != instance,
            directory=os.getcwd(),
            restart=[*command, "--ensure"],
        )
    except BaseException:
        if child is not None and child.poll() is None:
            child.terminate()
            child.wait(timeout=5)
        raise
