"""Approval, scheduling, isolation and results for temporary comparison batches."""

import json
import subprocess
import tempfile
import threading
import time
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from idea_collector import deployment, sandbox
from idea_collector.app import make_server, run_deployment_batch
from idea_collector.store import Radar


def plan(items, *, preview=True):
    return dict(
        pressure="healthy",
        held=[],
        total=len(items),
        deferred=0,
        execution_plan=[
            dict(id=r.get("task_id", f"deploy-{n}"), wave=0, subwave=0, after=[])
            for n, r in enumerate(items, 1)
        ],
    )


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Radar(Path(folder.name) / "collector.sqlite3")
        run, self.idea = self.store.start("seed", manual={"title": "内部标题"})
        self.store.finish(run, "ok")
        self.names = ["demo/first", "demo/second"]
        self.store.save_search(self.idea, [self.repo(n) for n in self.names])
        self.server = make_server(self.store)
        self.addCleanup(self.server.server_close)
        worker = threading.Thread(
            target=self.server.serve_forever, args=(0.01,), daemon=True
        )
        worker.start()
        self.addCleanup(worker.join, 3)
        self.addCleanup(self.server.shutdown)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.planner = self.mock(deployment, "make_swarm_plan", side_effect=plan)
        self.engine = self.mock(sandbox, "check_engine", return_value="")
        self.runner = self.mock(sandbox, "deploy", return_value=("passed", "2xx"))

    def mock(self, target, name, **kwargs):
        p = patch.object(target, name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def repo(self, name, sha="a"):
        url = "https://github.com/" + name
        return dict(
            full_name=name,
            url=url,
            stars=2,
            archived=False,
            language="Python",
            description="project",
            pushed_at="",
            activity="test",
            activity_at="2026-01-01",
            activity_url=f"{url}/commit/{sha * 40}",
        )

    def post(self, action, data, code=202, origin=True):
        headers = {"Content-Type": "application/json"}
        if origin:
            headers["Origin"] = self.origin
        with closing(HTTPConnection(*self.server.server_address, timeout=3)) as c:
            c.request("POST", "/api/deploy/" + action, json.dumps(data), headers)
            res = c.getresponse()
            result = json.load(res)
            self.assertEqual(res.status, code, result)
            return result

    def preview(self):
        return self.post("plan", {"projects": self.names})

    def wait(self, batch_id):
        for _ in range(150):
            b = self.store.deployment(batch_id)
            if b["finished"]:
                return b
            time.sleep(0.02)
        self.fail("batch did not finish")

    def test_only_matched_repositories_and_origin_allowed(self):
        self.post("plan", {"projects": self.names}, 403, origin=False)
        for projects in (
            [],
            ["unlinked/repo"],
            [{}],
            self.names * 2,
            ["-"],
            [1],
            ["demo/first"] * 31,
        ):
            self.post("plan", {"projects": projects}, 400)
        self.post("plan", {"projects": self.names, "command": "extra"}, 400)
        self.planner.assert_not_called()
        self.runner.assert_not_called()

    def test_preview_cannot_execute_and_stale_plan_needs_new_approval(self):
        b = self.preview()
        auth = {"id": b["id"], "confirmation": "批准部署"}
        self.assertNotIn("内部标题", str(self.planner.call_args))
        self.assertEqual(b["plan"]["images"], {"Python": sandbox.IMAGES["Python"]})
        run_deployment_batch(self.store, b["id"])
        self.post("approve", auth, 403, origin=False)
        for bad in (
            {"id": True},
            {"id": -1},
            {"confirmation": "yes"},
            {"command": "run"},
        ):
            self.post("approve", {**auth, **bad}, 400)
        self.store.save_project(self.repo(self.names[0], "b"))
        self.post("approve", auth, 400)
        self.runner.assert_not_called()

    def test_parallel_results_and_single_use_approval(self):
        gate = threading.Barrier(2, timeout=2)

        def verify(item, cancel):
            gate.wait()
            if item["full_name"] == self.names[1]:
                raise OSError("secret fallback")
            return "passed", "首页 HTTP 2xx"

        self.runner.side_effect = verify
        batch = self.preview()
        auth = dict(id=batch["id"], confirmation="批准部署")
        self.post("approve", auth)
        b = self.wait(batch["id"])
        self.assertEqual(b["status"], "有失败")
        self.assertEqual([i["status"] for i in b["items"]], ["passed", "failed"])
        self.assertTrue(all(i["started"] and i["finished"] for i in b["items"]))
        self.assertNotIn("secret fallback", str(b))
        self.assertFalse(self.planner.call_args.kwargs["preview"])
        self.post("approve", auth, 400)
        self.assertEqual(self.runner.call_count, 2)

    def test_capacity_is_rechecked_before_running(self):
        b = self.preview()
        self.planner.side_effect = None
        self.planner.return_value = dict(plan([]), pressure="critical")
        self.post("approve", dict(id=b["id"], confirmation="批准部署"))
        b = self.wait(b["id"])
        self.assertEqual(b["status"], "已暂停")
        self.assertTrue(all(i["status"] == "skipped" for i in b["items"]))
        self.runner.assert_not_called()

    def test_cancel_stops_next_wave(self):
        b = self.preview()
        start = threading.Event()

        def check(item, cancel):
            start.set()
            cancel.wait(3)
            return "cancelled", "已取消"

        self.runner.side_effect = check
        p = plan([{}, {}])
        p["execution_plan"][1]["wave"] = 1
        self.planner.side_effect = None
        self.planner.return_value = p
        self.post("approve", dict(id=b["id"], confirmation="批准部署"))
        self.assertTrue(start.wait(2))
        self.post("cancel", dict(id=b["id"]))
        self.assertEqual(self.wait(b["id"])["status"], "已取消")
        self.assertEqual(self.runner.call_count, 1)

    def test_unavailable_engine_cannot_be_approved(self):
        self.engine.return_value = "offline"
        b = self.preview()
        self.post("approve", dict(id=b["id"], confirmation="批准部署"), 400)
        self.runner.assert_not_called()


class IsolationTests(unittest.TestCase):
    def test_swarm_holds_and_deferred_are_not_dispatched(self):
        def task(key, notes):
            return dict(
                id=key,
                wave=0,
                subwave=0,
                bucket="P1-WAVE",
                window_fit="FIT",
                conflict_notes=notes,
            )

        raw = dict(
            schema_version="swarm-it.plan.v1",
            hold_list=[{"id": "a"}],
            host_capacity={"pressure_level": "healthy"},
            execution_plan=[
                task("a", []),
                task("b", ["deferred_by_host_capacity(high)"]),
                task("c", []),
            ],
        )
        result = deployment._schedule(raw, {"a", "b", "c"})
        self.assertEqual([t["id"] for t in result["execution_plan"]], ["c"])
        raw["execution_plan"].append(task("c", []))
        with self.assertRaises(ValueError):
            deployment._schedule(raw, {"a", "b", "c"})

    @patch.object(sandbox, "_docker")
    @patch.object(sandbox, "HTTPSConnection")
    def test_only_downloads_pinned_url_and_runs_fixed_isolated_container(
        self, https, docker
    ):
        response = https.return_value.getresponse.return_value
        response.status = 200
        response.length = 0
        response.read1.side_effect = [b"abc", b""]
        docker.return_value.returncode = 0
        item = dict(full_name="demo/first", sha="b" * 40, profile="Python")
        self.assertEqual(sandbox.deploy(item, threading.Event())[0], "passed")
        self.assertEqual(https.call_args.args[0], "codeload.github.com")
        self.assertEqual(
            https.return_value.request.call_args.args[1],
            "/demo/first/tar.gz/" + "b" * 40,
        )
        args = docker.call_args.args
        for option in (
            "--network=none",
            "--cap-drop=ALL",
            "--read-only",
            "--rm",
            "--user=65534:65534",
            "--memory=768m",
            "--cpus=1",
        ):
            self.assertIn(option, args)
        for option in ("--privileged", "-v", "-p", "--env", "--mount"):
            self.assertNotIn(option, args)

    @patch.object(sandbox, "_download")
    @patch.object(sandbox, "_docker")
    def test_timeout_removes_only_the_assigned_container(self, docker, download):
        docker.side_effect = [
            subprocess.TimeoutExpired("docker", 1),
            subprocess.CompletedProcess([], 0),
        ]
        with self.assertRaisesRegex(RuntimeError, "超时"):
            sandbox.deploy(dict(profile="Static"), threading.Event())
        run, cleanup = docker.call_args_list
        self.assertEqual(
            cleanup.args, ("rm", "-f", run.args[run.args.index("--name") + 1])
        )
