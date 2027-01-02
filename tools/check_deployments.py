"""Exercise the local --ensure command in isolated checkouts, without a model or GitHub."""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import re
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"
MIN_TRIALS = math.ceil(math.log(0.05) / math.log(0.99))


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def prompt_command():
    """Accept only the reviewed command shared by the README and both prompts."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    library = (ROOT / "idea_collector/static/prompts.md").read_text(encoding="utf-8")
    blocks = dict(re.findall(r"^## (.+)\n\n```text\n([\s\S]*?)\n```$", library, re.M))
    deploy = blocks["Deploy in this project"]
    check(
        f"### Deploy the collector\n\n```text\n{deploy}\n```" in readme,
        "README and dashboard deployment prompts differ",
    )
    for prompt in (deploy, blocks["Open the dashboard"]):
        commands = re.findall(r"^python .+$", prompt, re.M)
        check(
            commands == ["python -X utf8 -m idea_collector --ensure --port 8766"],
            "unexpected deployment command",
        )
        for token in ("--db", "/api/health", "/api/state", "/prompts.md", "instance"):
            check(token in prompt, f"prompt missing {token}")
    return commands[0].split()


def get(port, path):
    # Never follow redirects, use proxies or connect to a host named in CLI output.
    with closing(HTTPConnection(HOST, port, timeout=3)) as conn:
        conn.request("GET", path)
        response = conn.getresponse()
        check(response.status == 200, f"{path} returned {response.status}")
        return response.read()


def listener(db):
    if not db.is_file():
        return None
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=3)) as con:
        row = con.execute("SELECT value FROM config WHERE key='listener'").fetchone()
    if not row:
        return None
    info = json.loads(row[0])
    port, pid = info["port"], info["pid"]
    check(type(port) is int and 0 < port < 65536, "invalid port")
    check(type(pid) is int and pid > 1 and pid != os.getpid(), "invalid PID")
    UUID(info["instance"])
    return port, pid, info["instance"]


def verify_identity(record):
    port, pid, instance = record
    health = json.loads(get(port, "/api/health"))
    check((health["pid"], health["instance"]) == (pid, instance), "wrong listener")


def stop(record):
    # The instance must come from this trial's private database and still be live.
    try:
        verify_identity(record)
    except ConnectionRefusedError:
        return
    port, pid, _ = record
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        with socket.socket() as probe:
            probe.settimeout(0.2)
            if probe.connect_ex((HOST, port)) != 0:
                return
        time.sleep(0.02)
    raise TimeoutError("test service did not stop")


def exercise(root, case, number, records, argv):
    from idea_collector.store import Radar

    checkout = root / f"看板 #{number} [O'Brien] & project"
    package = checkout / "idea_collector"
    shutil.copytree(
        ROOT / "idea_collector",
        package,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    host = {
        root / "notes.txt": "keep me",
        root / ".git/config": '[remote "origin"]\nurl = original',
    }
    for path, text in host.items():
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")

    default = checkout / "data/ideas.sqlite3"
    db = (
        default
        if case["db"] == "default"
        else checkout / f"数据 #{number}/private & ideas.sqlite3"
    )
    expected = []
    if case["existing"]:
        store = Radar(db)
        run, _ = store.start("fixture", manual={"title": f"Existing idea {number}"})
        store.finish(run, "fixture")
        expected = store.state()["ideas"]

    with socket.socket() as holder:
        holder.bind((HOST, 0))
        preferred = 0 if case["port"] == "zero" else holder.getsockname()[1]
        if case["port"] == "occupied":
            holder.listen(1)
        if case["port"] != "occupied":
            holder.close()
        command = [sys.executable, *argv[1:-1], str(preferred)]
        if db != default:
            command.extend(
                [
                    "--db",
                    str(db if case["db"] == "absolute" else db.relative_to(checkout)),
                ]
            )
        for reuse in (False, True):
            result = subprocess.run(
                command,
                cwd=checkout,
                capture_output=True,
                timeout=45,
                env={**os.environ, "PYTHONPATH": "", "PYTHONDONTWRITEBYTECODE": "1"},
            )
            record = listener(db)
            if record:
                records.add(record)
            check(
                result.returncode == 0, result.stderr.decode("utf-8", "replace")[-600:]
            )
            out = json.loads(result.stdout)
            check(record and len(records) == 1, "missing or replaced listener")
            port, pid, instance = record
            check(
                out["reused"] is reuse
                and out["pid"] == pid
                and out["instance"] == instance,
                "incorrect instance, PID or reuse flag",
            )
            check(out["url"] == f"http://{HOST}:{port}/", "wrong dashboard URL")
            check(Path(out["database"]) == db, "wrong database")
            check(Path(out["directory"]) == checkout, "wrong working directory")
            check((out["ideas"], out["projects"]) == (len(expected), 0), "wrong counts")
            check(
                out["restart"]
                == [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-m",
                    "idea_collector",
                    "--db",
                    str(db),
                    "--port",
                    str(preferred),
                    "--ensure",
                ],
                "wrong restart command",
            )
            if preferred:
                check(
                    (port == preferred) == (case["port"] == "free"),
                    "port selection failed",
                )
            verify_identity(record)
            state = json.loads(get(port, "/api/state"))
            check(
                state["ideas"] == expected and not state["projects"],
                "wrong board content",
            )
            for name in (
                "ideas.html",
                "i18n.js",
                "guide-locales.js",
                "ideas.css",
                "driver.css",
                "ideas.js",
                "knowledge.css",
                "knowledge.js",
                "agentero.mjs",
                "driver.mjs",
                "prompts.md",
                "radar.svg",
            ):
                body = get(port, "/" if name == "ideas.html" else "/" + name)
                check(
                    body and body == (package / "static" / name).read_bytes(),
                    f"wrong {name}",
                )
            check(db == default or not default.exists(), "unexpected default database")
            for path, text in host.items():
                check(path.read_text(encoding="utf-8") == text, f"modified {path.name}")


def trial(i, argv):
    # Every block of 18 covers the full cross product. Six cover each dimension.
    case = dict(
        trial=i + 1,
        db=("default", "relative", "absolute")[(i + i // 6) % 3],
        existing=bool(i % 2),
        port=("free", "occupied", "zero")[i // 2 % 3],
    )
    records = set()
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="collector-check-") as temp:
            root = Path(temp).resolve()
            try:
                exercise(root, case, i + 1, records, argv)
            finally:
                case["seconds"] = round(time.monotonic() - start, 4)
                # A child can publish its record even if the launcher times out.
                for db in root.rglob("*.sqlite3"):
                    if record := listener(db):
                        records.add(record)
                for record in records:
                    stop(record)
    except Exception as exc:
        case["error"] = f"{type(exc).__name__}: {exc}"
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=300)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.trials < 1 or args.workers < 1:
        parser.error("trials and workers must be positive")
    sys.path.insert(0, str(ROOT))
    argv = prompt_command()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        cases = list(pool.map(lambda i: trial(i, argv), range(args.trials)))
    failures = [c for c in cases if "error" in c]
    durations = sorted(c["seconds"] for c in cases if "seconds" in c)
    smoke = args.trials < MIN_TRIALS
    report = dict(
        scope="Local CLI deployment and reuse only. Excludes network acquisition and GPT execution.",
        python=platform.python_version(),
        platform=platform.platform(),
        trials=args.trials,
        workers=args.workers,
        passed=args.trials - len(failures),
        failed=len(failures),
        pass_rate=1 - len(failures) / args.trials,
        p99_seconds=durations[math.ceil(len(durations) * 0.99) - 1]
        if durations
        else None,
        mode="smoke" if smoke else "zero-failure gate",
        gate_passed=None if smoke else not failures,
        # One-sided exact lower limit for all successes under an independent Bernoulli model.
        lower_95_if_iid=0.05 ** (1 / args.trials)
        if not smoke and not failures
        else None,
    )
    print(json.dumps(report, indent=2))
    for failed in failures[:5]:
        print(json.dumps(failed), file=sys.stderr)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(dict(report, cases=cases), indent=2) + "\n", encoding="utf-8"
        )
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
