"""Exercise the local radar with a temporary database and no external requests."""

import json
import os
import re
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from http.client import HTTPConnection
from pathlib import Path
from threading import Barrier, Event, Thread
from unittest.mock import patch

from idea_collector.app import collect, main, make_server
from idea_collector.config import CATEGORIES, TOPICS
from idea_collector.literature import CrossrefUnavailable
from idea_collector.store import SCHEMA, Radar


def project(name="demo/collector"):
    url = f"https://github.com/{name}"
    return dict(
        full_name=name,
        url=url,
        description="通用工具",
        language="Python",
        stars=11,
        archived=False,
        pushed_at="2026-01-02T12:00:00Z",
        activity="添加自动化场景",
        activity_url=url + "/commit/abc",
        activity_at="2026-01-02T10:00:00Z",
    )


def suggestion(age=0):
    return dict(
        title="回放用户反馈",
        category="用户体验",
        query="workflow automation",
        detail="离线对照两次反馈流程的完成率。",
        source_url="https://example.org/news/1",
        source_date=(date.today() - timedelta(days=age)).isoformat(),
    )


def paper():
    return dict(
        doi="10.1234/workflow", title="Evaluating workflows", authors="A. Example",
        venue="Research notes", abstract="Offline workflow comparison.",
        type="journal-article", published="2025-10", deposited="2025-11-03", citations=4,
    )


class RadarTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "radar.sqlite3"
        self.store = Radar(self.db, seed=False)

        def mock_service(name, result):
            service = patch(name, return_value=result)
            self.addCleanup(service.stop)
            return service.start()

        self.search = mock_service("idea_collector.app.search_projects", [project()])
        self.refresh = mock_service("idea_collector.app.refresh_project", project())
        self.papers = mock_service("idea_collector.app.search_papers", [paper()])
        self.refresh_paper = mock_service("idea_collector.app.refresh_paper", paper())
        self.discover = mock_service("idea_collector.model.discover", [suggestion()])

    def submit(self, title):
        job = self.store.start("录入灵感", manual={"title": title})
        self.assertIsNone(collect(self.store, job)["error"])
        return job[1]

    def test_default_board_is_empty_and_brief_has_shared_defaults(self):
        for _ in range(2):
            radar = Radar(self.db)
            state = radar.state()
            for key in ("ideas", "projects", "papers", "runs"):
                self.assertEqual(state[key], [])
            brief = radar.brief()
            self.assertEqual(brief["topics"], list(TOPICS))
            self.assertEqual(brief["categories"], list(CATEGORIES))
            self.assertEqual(brief["recent"], [])
        self.search.assert_not_called()

    def test_optional_seed_is_loaded_once_and_keeps_evidence(self):
        repo = project()
        event = dict(at="2026-01-02", text=repo["activity"], url=repo["activity_url"])
        example = dict(
            suggestion(), source_url=event["url"], project=dict(repo, events=[event])
        )
        path = self.db.parent / "examples.json"
        path.write_text(json.dumps([example]), encoding="utf-8")
        with patch("idea_collector.store.PACKAGE", self.db.parent):
            Radar(self.db)
            state = Radar(self.db).state()
        self.assertEqual(len(state["ideas"]), 1)
        self.assertEqual(len(state["runs"]), 1)
        self.assertEqual(state["projects"][0]["events"], [dict(event, kind="commit")])
        self.assertEqual(state["ideas"][0]["source_date"], event["at"])
        self.assertEqual(self.store.brief()["recent"], [])

    def test_brief_keeps_manual_titles_for_local_deduplication(self):
        self.submit("内部发布流程")
        self.store.add_ai([suggestion()])
        brief = self.store.brief()
        self.assertIn("内部发布流程", brief["titles"])
        self.assertEqual(brief["public_titles"], [suggestion()["title"]])

    def test_reopening_dashboard_reuses_listener(self):
        _, origin = self.http_client()
        port = origin.rsplit(":", 1)[1]
        with (
            patch("idea_collector.app.DATABASE", self.db),
            patch("sys.argv", ["idea_collector", "--open", "--port", port]),
            patch("webbrowser.open") as launch,
            patch("idea_collector.app.DashboardServer.serve_forever") as duplicate,
        ):
            main()
            duplicate.assert_not_called()
            launch.assert_called_once_with(origin + "/")

    def test_manual_duplicates_rejected_and_two_ideas_share_one_project(self):
        first = self.submit("  流程自动化  ")
        self.search.assert_called_once_with("流程自动化", limit=3)
        self.papers.assert_called_once_with("流程自动化", limit=3)
        with self.assertRaises(ValueError):
            self.store.start("重复", manual={"title": "流程-自动化！"})
        second = self.submit("用户反馈")
        self.store.schedule("每天 09:00")
        state = Radar(self.db, seed=False).state()
        self.assertEqual(state["schedule"], "每天 09:00")
        self.assertEqual(len(state["runs"]), 2)
        self.assertEqual(len(state["ideas"]), 2)
        self.assertEqual(len(state["projects"]), 1)
        self.assertCountEqual(state["projects"][0]["ideas"], [first, second])
        self.assertEqual(len(state["projects"][0]["events"]), 1)
        self.assertEqual(len(state["papers"]), 1)
        self.assertCountEqual(state["papers"][0]["ideas"], [first, second])

    def test_state_keeps_shared_and_distinct_matches_and_unlinked_ideas(self):
        # Same repository basename and paper title, but different owners and DOIs.
        self.search.side_effect = [
            [project(), project(), project("other/collector")], [project()], []
        ]
        self.papers.side_effect = [
            [paper()], [paper(), paper(), dict(paper(), doi="10.1234/other")], []
        ]
        first = self.submit("Workflow A")
        second = self.submit("Workflow B")
        isolated = self.submit("Workflow C")
        request, _ = self.http_client()
        state = request("/api/state")
        self.assertCountEqual([i["id"] for i in state["ideas"]], [first, second, isolated])
        self.assertCountEqual(
            [(p["full_name"], sorted(p["ideas"])) for p in state["projects"]],
            [("demo/collector", [first, second]), ("other/collector", [first])],
        )
        self.assertCountEqual(
            [(p["doi"], sorted(p["ideas"])) for p in state["papers"]],
            [("10.1234/workflow", [first, second]), ("10.1234/other", [second])],
        )

    def test_paper_search_and_refresh_failures_leave_github_and_saved_records_intact(self):
        idea_id = self.submit("持续跟踪")
        self.store.set_stage("paper", paper()["doi"], "调研中")
        self.papers.side_effect = RuntimeError("Crossref 暂时限流")
        self.refresh_paper.side_effect = RuntimeError("DOI 暂不可用")
        self.refresh.return_value = dict(project(), stars=55)
        result = collect(self.store, self.store.start("同步"))
        self.assertIn("Crossref 暂时限流", result["error"])
        self.assertIn("DOI 暂不可用", result["error"])
        state = self.store.state()
        self.assertIsNone(state["ideas"][0]["error"])
        self.assertIn("限流", state["ideas"][0]["paper_error"])
        self.assertEqual(state["projects"][0]["stars"], 55)
        self.assertEqual(state["papers"][0]["stage"], "调研中")
        self.assertEqual(state["papers"][0]["ideas"], [idea_id])
        self.papers.side_effect = self.refresh_paper.side_effect = None
        self.papers.return_value = []
        self.refresh_paper.return_value = dict(paper(), citations=7)
        result = collect(self.store, self.store.start("文献"), source="papers")
        self.assertIsNone(result["error"])
        self.assertIn("刷新 1 篇文献", result["summary"])
        state = self.store.state()
        self.assertIsNone(state["ideas"][0]["paper_error"])
        self.assertEqual(state["papers"][0]["citations"], 7)
        self.assertEqual(state["papers"][0]["stage"], "调研中")
        self.assertEqual(state["papers"][0]["events"][0]["kind"], "citations")
        self.assertEqual(self.search.call_count, 2)
        self.refresh.assert_called_once()

    def test_sync_keeps_old_activity_and_existing_links_when_search_returns_empty(self):
        idea_id = self.submit("流程复核")
        self.search.return_value = []
        url = project()["url"]
        self.refresh.return_value = dict(
            project(),
            stars=12,
            archived=True,
            activity="增加流程样例",
            activity_at="2026-01-04T08:00:00Z",
            activity_url=url + "/commit/def",
            release=dict(at="2026-01-03", text="v1", url=url + "/releases/tag/v1"),
        )
        for _ in range(2):
            self.assertIsNone(collect(self.store, self.store.start("同步"))["error"])
        saved = self.store.state()["projects"][0]
        self.assertEqual(saved["ideas"], [idea_id])
        self.assertEqual(saved["stars"], 12)
        self.assertTrue(saved["archived"])
        self.assertEqual(
            [e["kind"] for e in saved["events"]], ["commit", "release", "commit"]
        )
        self.assertEqual(
            [e["at"] for e in saved["events"]],
            ["2026-01-04", "2026-01-03", "2026-01-02"],
        )
        self.assertEqual(self.store.brief()["recent"][0]["text"], "增加流程样例")

    def test_board_upgrades_existing_records_and_sync_preserves_stages(self):
        path = self.db.with_name("legacy.sqlite3")
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript(SCHEMA)
            db.execute(
                "INSERT INTO ideas(id,title,title_key,detail,category,query,origin,created) "
                "VALUES(1,'反馈','反馈','','用户体验','workflow automation','手动','2026-01-01')"
            )
            db.execute(
                "INSERT INTO projects(full_name,url,checked) "
                "VALUES('demo/collector','https://github.com/demo/collector','2026-01-01')"
            )
            db.execute("INSERT INTO matches VALUES(1,'demo/collector')")
            db.execute("INSERT INTO config VALUES('schedule','每天 09:00')")
        store = Radar(path, seed=False)
        state = store.state()
        self.assertEqual(state["board_revision"], 0)
        self.assertEqual(state["stages"], ["待评估", "调研中", "验证中", "已采纳"])
        self.assertEqual(state["ideas"][0]["stage"], "待评估")
        self.assertEqual(state["projects"][0]["stage"], "待评估")
        store.set_stage("idea", 1, "已采纳")
        store.set_stage("project", "Demo/Collector", "验证中")
        self.assertIsNone(collect(store, store.start("更新项目"))["error"])
        state = Radar(path, seed=False).state()
        self.assertEqual(state["board_revision"], 2)
        self.assertEqual(state["ideas"][0]["stage"], "已采纳")
        self.assertEqual(state["projects"][0]["stage"], "验证中")
        self.assertEqual(state["projects"][0]["ideas"], [1])
        self.assertEqual(state["projects"][0]["stars"], 11)
        self.assertEqual(state["schedule"], "每天 09:00")

    def test_concurrent_moves_count_only_actual_changes(self):
        idea_id = self.submit("团队协作")
        jobs = [("idea", idea_id), ("project", "demo/collector")] * 2
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(
                pool.map(lambda item: self.store.set_stage(*item, "调研中"), jobs)
            )
        self.assertEqual({r["board_revision"] for r in results}, {1, 2})
        state = self.store.state()
        self.assertEqual(state["board_revision"], 2)
        self.assertEqual(state["projects"][0]["stage"], "调研中")
        self.assertEqual(state["ideas"][0]["stage"], "调研中")

    def test_search_failure_is_visible_and_retry_clears_it(self):
        self.search.side_effect = RuntimeError("检索限流")
        job = self.store.start("手动", manual={"title": "权限流程"})
        failed = collect(self.store, job)
        self.assertIn("检索限流", failed["error"])
        state = self.store.state()
        self.assertTrue(state["runs"][0]["finished"])
        self.assertEqual(state["ideas"][0]["error"], "检索限流")
        self.assertEqual(state["papers"][0]["ideas"], [job[1]])
        self.assertIsNone(state["ideas"][0]["paper_error"])
        self.search.side_effect = None
        retry = self.store.start("重新检索", idea_id=job[1])
        self.assertIsNone(collect(self.store, retry)["error"])
        self.assertIsNone(self.store.state()["ideas"][0]["error"])
        self.assertEqual(self.store.state()["projects"][0]["ideas"], [job[1]])

    def test_deployment_plan_is_pinned_and_requires_explicit_approval(self):
        idea_id = self.submit("流程复核")
        sha = "a" * 40
        pinned = project()
        pinned["activity_url"] = pinned["url"] + "/commit/" + sha
        pinned["activity"] = "Add isolated verification"
        self.store.save_search(idea_id, [pinned])
        plan = {"execution_plan": [{"id": "deploy-1", "wave": 0, "subwave": 0}]}
        batch = self.store.deployment_plan([pinned["full_name"]], plan)
        self.assertEqual(batch["status"], "待批准")
        self.assertEqual(batch["items"][0]["sha"], sha)
        self.assertEqual(batch["items"][0]["status"], "待部署")
        with self.assertRaisesRegex(ValueError, "批准部署"):
            self.store.approve_deployment(batch["id"], "开始")
        approved = self.store.approve_deployment(batch["id"], "批准部署")
        self.assertEqual(approved["status"], "排队中")

    def test_model_failure_does_not_stop_project_updates(self):
        self.submit("异常复盘")
        self.discover.side_effect = RuntimeError("模型连接失败")
        self.refresh.return_value = dict(project(), stars=85)
        outcome = collect(self.store, self.store.start("每日搜集"), model=True)
        self.assertIn("模型连接失败", outcome["error"])
        self.assertIn("异常复盘", self.discover.call_args.args[0]["titles"])
        self.assertEqual(self.store.state()["projects"][0]["stars"], 85)
        self.refresh_paper.assert_called_once_with(paper()["doi"])

    def test_model_and_report_use_the_same_source_and_title_deduplication(self):
        collect(self.store, self.store.start("每日搜集"), model=True)
        self.search.assert_called_once_with("workflow automation", limit=3)
        self.papers.assert_called_once_with("workflow automation", limit=3)
        report = self.db.with_suffix(".json")
        data = [
            dict(suggestion(), title="同一来源换个标题"),
            dict(suggestion(), source_url="https://example.org/news/2"),
            dict(
                suggestion(13), title="新提案", source_url="https://example.org/news/3"
            ),
        ]
        report.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")
        for _ in range(2):
            result = collect(self.store, self.store.start("导入"), report=report)
            self.assertIsNone(result["error"])
        ideas = self.store.state()["ideas"]
        self.assertEqual([i["title"] for i in ideas], ["新提案", "回放用户反馈"])
        self.assertTrue(all(i["origin"] == "AI" and i["searched"] for i in ideas))
        self.assertTrue(all(i["paper_searched"] for i in ideas))
        self.assertCountEqual(self.store.state()["papers"][0]["ideas"], [i["id"] for i in ideas])
        self.assertEqual(ideas[0]["source_date"], data[2]["source_date"])

    def test_manual_collection_polls_model_for_requested_rounds(self):
        second = dict(
            suggestion(), title="第二轮灵感", source_url="https://example.org/news/2"
        )
        self.discover.side_effect = [[suggestion()], [second]]
        result = collect(
            self.store, self.store.start("手动搜集"), model=True, rounds=2
        )
        self.assertIsNone(result["error"])
        self.assertEqual(self.discover.call_count, 2)
        self.assertIn("完成 2 轮", result["summary"])
        self.assertCountEqual(
            [item["title"] for item in self.store.state()["ideas"]],
            [suggestion()["title"], second["title"]],
        )

    def test_manual_collection_rejects_invalid_rounds(self):
        job = self.store.start("手动搜集")
        result = collect(self.store, job, model=True, rounds=11)
        self.assertIn("1 到 10", result["error"])
        self.assertEqual(self.discover.call_count, 0)

    def test_polling_matches_every_new_idea_and_uses_previous_evidence(self):
        self.discover.side_effect = [
            [
                dict(suggestion(), title=f"灵感 {i}", source_url=f"https://example.org/{i}")
                for i in range(start, start + 3)
            ]
            for start in (0, 3, 6)
        ]
        result = collect(self.store, self.store.start("手动搜集"), model=True, rounds=3)
        self.assertIsNone(result["error"])
        self.assertEqual(self.search.call_count, 9)
        self.assertEqual(self.papers.call_count, 9)
        self.assertIn("匹配 1 篇文献", result["summary"])
        second = self.discover.call_args_list[1].args[0]
        self.assertIn("灵感 0", second["titles"])
        self.assertEqual(second["recent"][0]["project"], "demo/collector")
        self.assertIn("匹配 1 个项目", result["summary"])

    def test_failed_round_preserves_results_and_reports_actual_count(self):
        self.discover.side_effect = [[suggestion()], RuntimeError("限流"), [suggestion()]]
        result = collect(self.store, self.store.start("手动搜集"), model=True, rounds=3)
        self.assertIn("完成 2/3 轮", result["summary"])
        self.assertIn("第 2/3 轮搜集失败", result["error"])
        self.assertEqual(len(self.store.state()["ideas"]), 1)
        self.assertEqual(self.search.call_count, 1)

    def test_sync_skips_an_active_idea_but_searches_the_rest(self):
        self.submit("other")
        self.search.reset_mock()
        self.papers.reset_mock()
        active = self.store.start("录入灵感", manual={"title": "busy"})
        result = collect(self.store, self.store.start("同步"))
        self.assertIsNone(result["error"])
        self.search.assert_called_once_with("other", limit=3)
        self.papers.assert_called_once_with("other", limit=3)
        self.assertIsNone(self.store.state()["ideas"][0]["searched"])
        self.assertIsNone(collect(self.store, active)["error"])
        self.search.assert_called_with("busy", limit=3)
        self.papers.assert_called_with("busy", limit=3)

    def test_model_backlog_skips_a_search_replaced_during_discovery(self):
        previous = self.submit("previous")
        self.search.reset_mock()
        self.papers.reset_mock()

        def rescan(*args, **kwargs):
            job = self.store.start("重新检索", idea_id=previous, query="current")
            self.assertIsNone(collect(self.store, job)["error"])
            # Push the completed rescan out of the dashboard's 100-run history.
            with self.store.connect() as db:
                db.executemany(
                    "INSERT INTO runs(label,started,finished) VALUES(?,?,?)",
                    [("客户端导入", "2026-01-01", "2026-01-01")] * 100,
                )
            return []

        self.discover.side_effect = rescan
        result = collect(self.store, self.store.start("手动搜集"), model=True)
        self.assertIsNone(result["error"])
        self.search.assert_called_once_with("current", limit=3)
        self.papers.assert_called_once_with("current", limit=3)

    def test_crossref_outage_defers_unrequested_searches_without_marking_them_failed(self):
        self.submit("previous")
        previous = self.store.state()["ideas"][0]
        self.papers.reset_mock()
        self.papers.side_effect = CrossrefUnavailable("Crossref 暂时限流")
        self.discover.side_effect = [
            [suggestion()],
            [dict(suggestion(), title="第二轮灵感", source_url="https://example.org/news/2")],
        ]
        result = collect(self.store, self.store.start("手动搜集"), model=True, rounds=2)
        self.papers.assert_called_once()
        self.assertIn("暂时限流", result["error"])
        self.assertIn("暂缓 2 次文献检索", result["summary"])
        deferred, failed, old = self.store.state()["ideas"]
        self.assertIsNone(deferred["paper_searched"])
        self.assertIsNone(deferred["paper_error"])
        self.assertTrue(deferred["searched"])
        self.assertIn("暂时限流", failed["paper_error"])
        self.assertEqual(old["paper_searched"], previous["paper_searched"])
        self.assertIsNone(old["paper_error"])
        self.papers.side_effect = None
        self.assertIsNone(collect(self.store, self.store.start("同步"))["error"])
        self.assertTrue(all(i["paper_searched"] for i in self.store.state()["ideas"]))

    def test_sync_only_counts_results_saved_for_the_current_query(self):
        run, idea = self.store.start("录入灵感", manual={"title": "previous"})
        self.store.finish(run, "ok")

        def change_query():
            job, _ = self.store.start("重新检索", idea_id=idea, query="current")
            self.store.finish(job, "ok")

        waiting = Barrier(2, action=change_query, timeout=5)

        def delayed_search(item):
            def search(*args, **kwargs):
                waiting.wait()
                return [item]

            return search

        self.search.side_effect = delayed_search(project())
        self.papers.side_effect = delayed_search(paper())
        result = collect(self.store, self.store.start("同步"))
        self.assertIsNone(result["error"])
        self.assertIn("匹配 0 个项目，匹配 0 篇文献", result["summary"])
        self.assertNotIn("RepoSim4Py", result["summary"])
        self.assertEqual(self.store.state()["projects"], [])
        self.assertEqual(self.store.state()["papers"], [])

    def test_superseded_search_ignores_late_results_and_errors_before_validation(self):
        run, idea = self.store.start("录入灵感", manual={"title": "previous"})
        self.store.finish(run, "ok")
        run, _ = self.store.start("重新检索", idea_id=idea, query="current")
        sources = (
            (self.store.save_search, project(), "repository"),
            (self.store.save_paper_search, paper(), "abstract"),
        )
        for save, item, basis in sources:
            current = dict(item, similarity=dict(score=0.8, basis=basis))
            self.assertTrue(save(idea, [current], query="current"))
        self.store.finish(run, "ok")
        before = self.store.state()

        for save, item, basis in sources:
            late = dict(item, similarity=dict(score=0.1, basis=basis))
            self.assertFalse(save(idea, [late], query="previous"))
            self.assertFalse(save(idea, [], "offline", query="previous"))
            self.assertFalse(save(idea, [], "bad\0message", query="previous"))
        self.assertFalse(self.store.save_paper_search(idea, None, query="previous"))
        with self.assertRaises(ValueError):
            self.store.save_paper_search(idea, [], "bad\0message", query="current")
        with self.assertRaises(ValueError):
            self.store.save_paper_search(idea, None, query="current")
        self.assertEqual(self.store.state(), before)

    def test_bad_reports_roll_back_the_entire_batch(self):
        second = dict(
            suggestion(), title="第二条", source_url="https://example.org/news/2"
        )
        for bad in (
            {"source_url": ""},
            {"source_url": "http://example.org"},
            {"source_url": "https://name@example.org"},
            {"source_date": suggestion(14)["source_date"]},
            {"source_date": suggestion(-1)["source_date"]},
            {"source_date": "无日期"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.store.add_ai([suggestion(), {**second, **bad}])
        for bad in ({"ideas": []}, [suggestion()] * 4):
            with self.assertRaises(ValueError):
                self.store.add_ai(bad)
        self.assertEqual(self.store.state()["ideas"], [])

    def test_only_one_concurrent_sync_can_claim_the_same_job(self):
        ready = Barrier(4, timeout=5)

        def start(_):
            ready.wait()
            try:
                return self.store.start("同步")
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = [j for j in pool.map(start, range(4)) if j]
        self.assertEqual(len(jobs), 1)
        self.assertEqual(len(self.store.state()["runs"]), 1)
        self.store.finish(jobs[0][0], "完成")
        self.assertNotEqual(self.store.start("同步"), jobs[0])

    def http_client(self):
        server = make_server(self.store)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        def request(path, payload=None, status=200, **headers):
            headers.setdefault("Content-Type", "application/json")
            with closing(HTTPConnection(*server.server_address, timeout=5)) as conn:
                if payload is None:
                    conn.request("GET", path, headers=headers)
                else:
                    body = (
                        payload if isinstance(payload, bytes) else json.dumps(payload)
                    )
                    conn.request("POST", path, body, headers)
                response = conn.getresponse()
                data = response.read()
                self.assertEqual(response.status, status, data)
                if response.headers.get_content_type() == "text/plain":
                    return data.decode("utf-8")
                return json.loads(data)

        return request, f"http://127.0.0.1:{server.server_port}"

    @patch.dict(os.environ, OPENAI_API_KEY="", OPENROUTER_API_KEY="", OPENAI_BASE_URL="")
    @patch("idea_collector.model._router_profile", return_value=None)
    def test_model_setup_is_local_and_confined_to_one_server(self, profile):
        request, origin = self.http_client()
        path = "/api/model-config"
        payload = dict(provider="OpenRouter", key="sk-or-v1-" + "0" * 64)
        empty = dict(configured=False, openrouter_configured=False, session=False)
        active = dict(configured=True, openrouter_configured=True, session=True)
        request(path, payload, 403)
        request(path, payload, 403, Origin="https://example.org")
        request(path, dict(payload, provider="OpenAI"), 400, Origin=origin)
        request(path, dict(payload, extra=True), 400, Origin=origin)
        self.assertEqual(request(path), empty)
        self.assertEqual(request(path, payload, Origin=origin), active)
        error = request(path, dict(payload, key="wrong-secret"), 400, Origin=origin)
        self.assertNotIn("wrong-secret", str(error))
        self.assertEqual(request(path), active)
        self.assertFalse(os.environ["OPENROUTER_API_KEY"])
        self.assertNotIn(payload["key"], str(request("/api/state")))
        self.assertNotIn(payload["key"].encode(), self.db.read_bytes())
        self.store = Radar(self.db.with_name("other.sqlite3"), seed=False)
        other, _ = self.http_client()
        self.assertEqual(other(path), empty)
        request(path, {"action": "clear"}, 403)
        self.assertEqual(request(path), active)
        self.assertEqual(request(path, {"action": "clear"}, Origin=origin), empty)

    @patch.dict(os.environ, OPENAI_BASE_URL="")
    def test_dashboard_key_reaches_manual_rounds_and_module_comparison(self):
        request, origin = self.http_client()
        key = "sk-or-v1-" + "1" * 64
        request("/api/model-config", dict(provider="OpenRouter", key=key), Origin=origin)
        finished = Event()
        finish = self.store.finish

        def record(*args):
            finish(*args)
            finished.set()

        with patch.object(self.store, "finish", record):
            request("/api/collect", {"rounds": 2}, 202, Origin=origin)
            self.assertTrue(finished.wait(5))
        self.assertEqual([c.kwargs["router_key"] for c in self.discover.call_args_list], [key, key])
        with patch("idea_collector.model.analyze_modules", return_value={}) as compare:
            request("/api/module-comparisons", {"provider": "OpenRouter"}, Origin=origin)
            self.assertEqual(compare.call_args.kwargs["router_key"], key)
        self.assertNotIn(key, str(request("/api/state")))

    def test_english_prompt_library_is_static_and_separate_from_saved_ideas(self):
        self.submit("Private backlog entry")
        before = self.store.state()
        request, origin = self.http_client()
        request("/prompts.md", status=403, Origin="https://example.org")
        guide = request("/prompts.md", Origin=origin)
        self.assertNotIn("Private backlog entry", guide)
        # Every heading must have a complete copyable block, including on Windows.
        guide = guide.replace("\r\n", "\n")
        blocks = re.findall(r"^## (.+)\n\n```text\n([\s\S]*?)\n```$", guide, re.M)
        self.assertEqual(len(blocks), guide.count("\n## "))
        prompts = dict(blocks)
        self.assertEqual(len(prompts), len(blocks))
        self.assertIn("POST /api/ideas", prompts["Capture an idea"])
        self.assertIn(
            "https://github.com/Vuiora/idea-auto-collector",
            prompts["Deploy in this project"],
        )
        self.assertEqual(self.store.state(), before)

    def test_paper_map_references_are_local_and_separate_from_board_state(self):
        request, origin = self.http_client()
        self.assertEqual(request("/api/paper-references"), {})
        self.store.save_paper(dict(paper(), reference_dois=["10.1234/Other"]))
        request("/api/paper-references", status=403, Origin="https://example.org")
        self.assertEqual(
            request("/api/paper-references", Origin=origin),
            {"10.1234/workflow": ["10.1234/other"]},
        )
        self.assertNotIn("10.1234/other", str(request("/api/state")))
        self.papers.assert_not_called()
        self.refresh_paper.assert_not_called()

    def test_project_map_is_scoped_to_tracked_repos_and_preserves_cache(self):
        self.submit("项目全景")
        before = self.store.state()
        request, origin = self.http_client()
        path = "/api/project-network"
        payload = {"project": "Demo/Collector"}
        from idea_collector.store import now
        snapshot = dict(fetched_at=now(), nodes=[dict(id="demo/collector")], edges=[], errors=[])
        with patch("idea_collector.app.project_network", return_value=snapshot) as network:
            request(path, payload, 403)
            request(path, payload, 403, Origin="https://example.org")
            for bad in ({}, {"project": "demo/missing"}, {"project": []},
                        dict(payload, refresh=1), dict(payload, url="https://example.org")):
                request(path, bad, 400, Origin=origin)
            network.assert_not_called()
            self.assertEqual(request(path, payload, Origin=origin), snapshot)
            self.assertEqual(request(path, payload, Origin=origin), snapshot)
            network.assert_called_once_with("demo/collector")
            self.assertEqual(Radar(self.db).project_snapshot("demo/collector")[1], snapshot)
            network.side_effect = RuntimeError("offline")
            result = request(path, dict(payload, refresh=True), Origin=origin)
            self.assertEqual(result, dict(snapshot, stale="offline"))
            self.assertEqual(self.store.project_snapshot("demo/collector")[1], snapshot)
        self.assertEqual(self.store.state(), before)

    def test_http_moves_cards_without_triggering_collection(self):
        idea_id = self.submit("反馈汇总")
        request, origin = self.http_client()
        move = {"kind": "idea", "id": idea_id, "stage": "验证中"}
        request("/api/stage", move, 403, Origin="https://example.org")
        request("/api/stage", move, 403, Host="example.org")
        for invalid in (
            {},
            {"kind": "idea"},
            dict(move, extra=True),
            dict(move, stage="未知"),
            dict(move, id=True),
            dict(move, id=2**64),
            dict(move, id=999),
            dict(move, kind="other"),
            dict(move, kind="project"),
            dict(move, kind="project", id="demo/missing"),
            dict(move, id="1"),
        ):
            request("/api/stage", invalid, 400)
        self.assertEqual(request("/api/state")["board_revision"], 0)
        for _ in range(2):
            result = request("/api/stage", move, Origin=origin)
            self.assertEqual(result, {"stage": "验证中", "board_revision": 1})
        result = request(
            "/api/stage", dict(kind="project", id="demo/collector", stage="调研中")
        )
        self.assertEqual(result, {"stage": "调研中", "board_revision": 2})
        state = request("/api/state")
        self.assertEqual(state["board_revision"], 2)
        self.assertEqual(state["ideas"][0]["stage"], "验证中")
        self.assertEqual(state["projects"][0]["stage"], "调研中")
        self.assertEqual(len(state["runs"]), 1)
        self.search.assert_called_once()
        self.refresh.assert_not_called()

    def test_preview_and_manual_search_use_the_same_description_keywords(self):
        request, origin = self.http_client()
        form = dict(title="工具计划", detail="用时间序列预测销量，监测传感器数据。")
        before = self.store.state()
        request("/api/keywords", form, 403, Origin="https://example.org")
        for bad in (
            {}, {"query": "foo"}, {"title": None}, {"detail": []},
            {"detail": "a" * 501}, {"title": "a" * 61}, {"detail": "bad\0text"},
        ):
            request("/api/keywords", bad, 400)
        result = request("/api/keywords", form, Origin=origin)
        self.assertEqual(set(result), {"query", "terms"})
        self.assertEqual(result["query"], "time series forecasting")
        self.assertIn("sales", result["terms"])
        self.assertEqual(request("/api/keywords", {"title": form["title"]}), {"query": "", "terms": []})
        self.assertEqual(before, self.store.state())
        for service in (self.search, self.papers, self.discover):
            service.assert_not_called()

        for index, (fields, expected) in enumerate((
            ({}, result["query"]), ({"query": "  "}, result["query"]),
            ({"query": "custom +terms -example"}, "custom +terms -example"),
            ({"detail": "希望实现这个功能。"}, "工具计划3"),
        )):
            job = self.store.start("录入", manual={**form, "title": f"工具计划{index}", **fields})
            self.assertIsNone(collect(self.store, job)["error"])
            self.search.assert_called_with(expected, limit=3)
            self.papers.assert_called_with(expected, limit=3)
            self.assertEqual(self.store.state()["ideas"][0]["query"], expected)
        self.assertNotIn(form["detail"], str(self.store.assistant_state()))
        self.assertNotIn(result["query"], str(self.store.assistant_state()))

    def test_invalid_rules_do_not_start_a_run_or_change_an_existing_idea(self):
        request, _ = self.http_client()
        idea = self.submit("工具检索")
        before = self.store.state()
        for query in ('"open', "foo|", "a|b c|d|e", "-tutorial", "+nlp -NLP",
                      "topic IS : PRIVATE", "topic token=fake_value", "a@example.org"):
            with self.subTest(query=query):
                request("/api/ideas", dict(title="新想法", query=query), 400)
                request("/api/sync", dict(id=idea, query=query), 400)
        self.assertEqual(before, self.store.state())
        self.search.assert_called_once()
        self.papers.assert_called_once()

    def test_sync_rejects_out_of_range_idea_ids_without_starting_collection(self):
        request, _ = self.http_client()
        for idea_id in (-(2**63) - 1, 0, 2**63):
            for fields in ({}, {"query": "workflow review"}, {"source": "papers"}):
                with self.subTest(idea_id=idea_id, fields=fields):
                    response = request("/api/sync", {"id": idea_id, **fields}, 400)
                    self.assertTrue(response["error"])
        self.assertEqual(request("/api/state")["runs"], [])
        self.search.assert_not_called()
        self.papers.assert_not_called()

    def test_http_accepts_only_valid_local_requests_and_starts_a_search(self):
        request, origin = self.http_client()
        form = {"title": "流程偏差", "query": "workflow review", "category": "用户体验"}
        request("/api/state", status=403, Host="example.org")
        request("/api/ideas", form, 403, Origin="https://example.org")
        request("/api/ideas", form, 400, **{"Content-Type": "text/plain"})
        for bad in (
            b"{",
            b"x" * 8193,
            [],
            {},
            {"title": "!"},
            {"title": "长" * 61},
            {**form, "category": "未知"},
            {**form, "query": 12},
        ):
            request("/api/ideas", bad, 400)
        for invalid_id in (True, 999, 2**68):
            request("/api/sync", {"id": invalid_id}, 400)
        self.assertEqual(request("/api/state")["runs"], [])
        self.search.assert_not_called()

        finished = Event()
        finish = self.store.finish

        def record(*args, **kwargs):
            finish(*args, **kwargs)
            finished.set()

        with patch.object(self.store, "finish", record):
            job = request("/api/ideas", form, 202, Origin=origin)
            self.assertTrue(finished.wait(5))
        state = request("/api/state")
        self.search.assert_called_once_with("workflow review", limit=3)
        self.assertEqual(state["projects"][0]["ideas"], [job["idea"]])
        self.assertEqual(state["runs"][0]["id"], job["run"])
        self.assertIsNone(state["runs"][0]["error"])
        request("/api/ideas", form, 400)
        finished.clear()
        with patch.object(self.store, "finish", record):
            request("/api/sync", {"id": job["idea"], "query": "  "}, 400)
            request(
                "/api/sync", {"id": job["idea"], "query": "workflow automation"}, 202
            )
            self.assertTrue(finished.wait(5))
        self.assertEqual(
            request("/api/state")["ideas"][0]["query"], "workflow automation"
        )
        self.search.assert_called_with("workflow automation", limit=3)
        self.papers.assert_called_with("workflow automation", limit=3)
        finished.clear()
        with patch.object(self.store, "finish", record):
            request("/api/sync", {"source": "papers", "id": None}, 400)
            request("/api/sync", {"source": "papers", "query": "private"}, 400)
            request("/api/sync", {"source": "papers", "id": job["idea"]}, 202)
            self.assertTrue(finished.wait(5))
        self.assertEqual(self.papers.call_count, 3)
        self.assertEqual(self.search.call_count, 2)
        self.refresh_paper.assert_not_called()
        request("/api/stage", dict(kind="paper", id=paper()["doi"], stage="验证中"))
        self.assertEqual(request("/api/state/assistant")["papers"][0]["stage"], "验证中")

    def test_http_starts_a_manual_multi_round_collection(self):
        request, origin = self.http_client()
        request("/api/collect", {"rounds": 2}, 403)
        request("/api/collect", {"rounds": True}, 400, Origin=origin)
        request("/api/collect", {"rounds": 1.5}, 400, Origin=origin)
        request("/api/collect", {"rounds": 0}, 400, Origin=origin)
        request("/api/collect", {"rounds": 11}, 400, Origin=origin)
        finished = Event()
        finish = self.store.finish

        def record(*args, **kwargs):
            finish(*args, **kwargs)
            finished.set()

        with patch.object(self.store, "finish", record):
            result = request("/api/collect", {"rounds": 2}, 202, Origin=origin)
            self.assertEqual(result["rounds"], 2)
            self.assertTrue(finished.wait(5))
        self.assertEqual(self.discover.call_count, 2)
        self.assertTrue(self.discover.call_args.kwargs["manual"])
        run = self.store.state()["runs"][0]
        self.assertIn("完成 2 轮", run["summary"])
