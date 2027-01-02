"""Regression checks for the prompts and the local dashboard launcher."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Barrier, Thread
from unittest.mock import patch

from idea_collector import deployment
from idea_collector.app import main, make_server
from idea_collector.store import Radar
from tools.check_deployments import ROOT, get, listener, prompt_command, stop


class ScheduleTests(unittest.TestCase):
    def schedule(self, *tasks, held=(), deferred=()):
        plan = dict(
            schema_version="swarm-it.plan.v1",
            hold_list=[{"id": key} for key in held],
            missed_parallelism={"items": [
                {"kind": "host_capacity_deferred", "task": key} for key in deferred
            ]},
            host_capacity={"pressure_level": "healthy"},
            execution_plan=[
                dict(bucket="P1-WAVE", window_fit="FIT", conflict_notes=[], subwave=0, **task)
                for task in tasks
            ],
        )
        return deployment._schedule(plan, {task["id"] for task in tasks})

    def test_blocked_dependencies_do_not_leave_an_approvable_plan(self):
        for blockers in ({"held": ["a"]}, {"deferred": ["a"]}):
            with self.subTest(blockers=blockers):
                result = self.schedule(
                    dict(id="c", wave=2, serialized_after=["b"]),
                    dict(id="b", wave=1, depends_on=["a"]),
                    dict(id="a", wave=0),
                    **blockers,
                )
                self.assertEqual(result["execution_plan"], [])
                self.assertEqual(result["deferred"], 3)

    def test_blocked_branch_does_not_drop_independent_tasks_or_reorder_plan(self):
        result = self.schedule(
            dict(id="blocked", wave=1, depends_on=["a", "b"]),
            dict(id="later", wave=1, serialized_after=["b"]),
            dict(id="a", wave=0),
            dict(id="b", wave=0),
            dict(id="parallel", wave=0),
            held=["a"],
        )
        tasks = result["execution_plan"]
        self.assertEqual([task["id"] for task in tasks], ["later", "b", "parallel"])
        self.assertEqual(tasks[0]["after"], ["b"])
        self.assertEqual(result["deferred"], 2)
        self.assertEqual(result["held"], ["a"])


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / "项目 & sample.sqlite3"

    def start(self, store, port=0):
        server = make_server(store, port, fallback=True)
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.shutdown)
        return server

    def cli(self, db, port=0):
        return subprocess.run(
            [sys.executable, *prompt_command()[1:-1], str(port), "--db", str(db)],
            cwd=ROOT,
            capture_output=True,
            timeout=45,
        )

    def test_health_is_local_and_does_not_expose_the_path(self):
        server = self.start(Radar(self.path))
        health = json.loads(get(server.server_port, "/api/health"))
        self.assertEqual(health, server.identity)
        self.assertEqual(set(health), {"instance", "pid"})
        self.assertEqual(health["pid"], os.getpid())
        for header in ({"Origin": "https://example.org"}, {"Host": "example.org"}):
            with closing(HTTPConnection(*server.server_address, timeout=3)) as conn:
                conn.request("GET", "/api/health", headers=header)
                self.assertEqual(conn.getresponse().status, 403)

    def test_copy_of_live_database_never_reuses_original_listener(self):
        original = Radar(self.path)
        first = self.start(original)
        copy = self.root / "copy.sqlite3"
        shutil.copyfile(self.path, copy)
        other = Radar(copy)
        run, idea = other.start("test", manual={"title": "Only on the second board"})
        other.finish(run, "ok")
        other.set_stage("idea", idea, "调研中")
        second = self.start(other, first.server_port)
        self.assertNotEqual(first.server_port, second.server_port)
        self.assertNotEqual(first.identity, second.identity)
        for store, server, count in ((original, first, 0), (other, second, 1)):
            result = deployment.ensure(store, first.server_port)
            self.assertTrue(result["reused"])
            self.assertEqual(result["instance"], server.identity["instance"])
            self.assertEqual(result["ideas"], count)
            self.assertEqual(result["database"], str(store.path))
        self.assertEqual(other.state()["ideas"][0]["stage"], "调研中")

    def test_reopen_explicit_relative_database_ignores_other_port(self):
        server = self.start(Radar(self.path))
        # A real CLI invocation resolves a relative path in its own working directory.
        with (
            patch(
                "sys.argv",
                ["collector", "--open", "--port", "0", "--db", self.path.name],
            ),
            patch("webbrowser.open") as launch,
            patch("idea_collector.app.DashboardServer.serve_forever") as duplicate,
        ):
            old = Path.cwd()
            try:
                os.chdir(self.root)
                main()
            finally:
                os.chdir(old)
            duplicate.assert_not_called()
            launch.assert_called_once_with(f"http://127.0.0.1:{server.server_port}/")

    def test_reject_changed_identity_asset_or_invalid_state(self):
        server = self.start(Radar(self.path))
        info = dict(server.identity, port=server.server_port)
        with self.assertRaisesRegex(ValueError, "identity"):
            deployment.verify(dict(info, instance="stale"))
        for target, required in (("/ideas.js", "mismatch"), ("/api/state", "Invalid")):

            def broken(port, path, timeout=3, target=target):
                return b"{}" if path == target else get(port, path)

            with (
                patch.object(deployment, "_get", broken),
                self.assertRaisesRegex(ValueError, required),
            ):
                deployment.verify(info)
            if target == "/ideas.js":
                with patch.object(deployment, "_get", broken):
                    reused = deployment.verify(info, strict_assets=False)
                self.assertEqual(reused["instance"], info["instance"])

    def test_startup_race_and_restart_use_one_instance(self):
        ready = Barrier(4, timeout=10)

        def launch(_):
            ready.wait()
            return self.cli(self.path)

        try:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(launch, range(4)))
            for result in results:
                self.assertEqual(result.returncode, 0, result.stderr)
            out = [json.loads(result.stdout) for result in results]
            self.assertEqual(sum(not item["reused"] for item in out), 1)
            self.assertEqual(len({item["instance"] for item in out}), 1)
            self.assertEqual(len({item["pid"] for item in out}), 1)
            port, pid, instance = listener(self.path)
            self.assertEqual((pid, instance), (out[0]["pid"], out[0]["instance"]))
            self.assertEqual(json.loads(get(port, "/api/state"))["ideas"], [])
            # Exercise the printed restart command after an actual process exit.
            stop((port, pid, instance))
            again = subprocess.run(
                out[0]["restart"],
                cwd=out[0]["directory"],
                capture_output=True,
                timeout=45,
            )
            self.assertEqual(again.returncode, 0, again.stderr)
            restarted = json.loads(again.stdout)
            self.assertFalse(restarted["reused"])
            self.assertNotEqual(restarted["instance"], instance)
            self.assertEqual(Path(restarted["database"]), self.path)
        finally:
            if record := listener(self.path):
                stop(record)

    def test_invalid_arguments_fail_without_claiming_success(self):
        for port in (-1, 65536):
            result = self.cli(self.path, port)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(result.stdout)
            self.assertFalse(self.path.exists())
        self.path.write_bytes(b"an unrelated file")
        result = self.cli(self.path)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)
        self.assertEqual(self.path.read_bytes(), b"an unrelated file")
