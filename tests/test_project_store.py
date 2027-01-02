"""Offline checks for project sources and refreshes on the local board."""

import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch

from idea_collector.store import SCHEMA, Radar


def suggestion(title, source):
    return dict(
        title=title, query="test tools", source_url=source, source_date=date.today().isoformat()
    )


class ProjectStoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "projects.sqlite3"
        self.repo = dict(
            full_name="Acme/Tool", url="https://github.com/Acme/Tool",
            description="Old description", stars=1, language="Python", pushed_at="", archived=False,
        )

    def test_source_links_in_either_order_and_keeps_search_matches(self):
        store = Radar(self.path, seed=False)
        commit = "https://github.com/acme/tool/commit/" + "a" * 40
        (first,) = store.add_ai([suggestion("Commit", commit)])
        run, manual = store.start("test", manual={"title": "Manual"})
        store.save_search(manual, [self.repo])
        store.finish(run, "ok")
        self.assertEqual(store.state()["projects"][0]["ideas"], [manual, first])
        root = self.repo["url"]
        second, third = store.add_ai([
            suggestion("Homepage", root),
            suggestion("Readme", root + "?tab=readme#usage"),
        ])
        linked = [third, second, manual, first]
        self.assertEqual(store.state()["projects"][0]["ideas"], linked)
        store.save_search(first, [self.repo])
        store.save_project(self.repo)
        state = store.state()
        self.assertEqual(state["projects"][0]["ideas"], linked)
        self.assertEqual(state["ideas"][-1]["source_url"], commit)

    def test_source_links_only_exact_github_repositories(self):
        store = Radar(self.path, seed=False)
        store.save_project(self.repo)
        for i, url in enumerate((
            "https://github.com.example.org/acme/tool/commit/abc",
            "https://example.org/?url=https://github.com/acme/tool",
            "https://github.com/acme/tool-extra/releases/tag/v2",
            "https://github.com/other/tool",
            "https://github.com/acme/tool%2Fother",
        )):
            store.add_ai([suggestion(f"Wrong source {i}", url)])
        self.assertEqual(store.state()["projects"][0]["ideas"], [])

    def test_existing_sources_are_backfilled_once_and_keep_stages(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript(SCHEMA)
            db.execute("ALTER TABLE ideas ADD COLUMN source_doi TEXT")
            db.execute("ALTER TABLE projects ADD COLUMN stage TEXT DEFAULT '待评估'")
            db.execute(
                "INSERT INTO projects(full_name,url,checked,stage) VALUES(?,?,?,?)",
                (self.repo["full_name"], self.repo["url"], "2026-01-01", "验证中"),
            )
            db.executemany(
                """INSERT INTO ideas(title,title_key,detail,category,query,origin,created,source_url)
                   VALUES(?,?,'','其他','tools','AI','2026-01-01',?)""",
                [("Old", "old", self.repo["url"]), ("Later", "later", "https://github.com/a/b")],
            )
        first = Radar(self.path, seed=False).state()["projects"][0]
        self.assertEqual(first["ideas"], [1])
        self.assertEqual(first["stage"], "验证中")
        with patch("idea_collector.store._index_project_source") as index:
            store = Radar(self.path, seed=False)
            store.save_project(dict(self.repo, full_name="a/b", url="https://github.com/a/b"))
            index.assert_not_called()
        self.assertEqual([p["ideas"] for p in store.state()["projects"]], [[1], [2]])

    def test_refresh_prefers_updated_description_without_erasing_it_on_missing_data(self):
        store = Radar(self.path, seed=False)
        store.save_project(self.repo)
        store.set_stage("project", self.repo["full_name"], "已采纳")
        for description in ("New description", "", "  ", None):
            store.save_project(dict(self.repo, description=description, stars=2))
            project = store.state()["projects"][0]
            self.assertEqual(project["description"], "New description")
            self.assertEqual(project["stars"], 2)
            self.assertEqual(project["stage"], "已采纳")

    def test_mixed_case_sync_keeps_one_history_and_distinct_release_tags(self):
        store = Radar(self.path, seed=False)
        run, manual = store.start("test", manual={"title": "Manual"})
        root = self.repo["url"]
        day = "2026-01-03"
        commit = "/commit/" + "a" * 40
        tag = "/releases/tag/v1"
        history = [
            dict(at=day, text="Commit", url=root + commit),
            dict(at=day, text="Release", url=root + tag),
        ]
        store.save_search(manual, [dict(self.repo, events=history)])
        store.finish(run, "ok")
        store.set_stage("project", self.repo["full_name"], "验证中")
        (other,) = store.add_ai([suggestion("Related", root.lower() + commit)])

        update = dict(
            self.repo, full_name="acme/tool", url=root.lower(), stars=42,
            activity_at=day, activity="Commit", activity_url=root.lower() + commit,
            release=dict(at=day, text="Release", url=root.lower() + tag),
        )
        store.save_project(update)
        update["release"] = dict(
            at=day, text="Uppercase tag", url=root.lower() + "/releases/tag/V1"
        )
        store.save_search(other, [update])

        (project,) = store.state()["projects"]
        self.assertEqual(project["full_name"], "Acme/Tool")
        self.assertEqual(project["stage"], "验证中")
        self.assertEqual(project["ideas"], [other, manual])
        self.assertEqual(project["stars"], 42)
        self.assertCountEqual(
            [event["url"] for event in project["events"]],
            [root + commit, root + tag, root + "/releases/tag/V1"],
        )

    def test_mixed_case_refresh_can_pin_the_newest_commit(self):
        store = Radar(self.path, seed=False)
        run, idea = store.start("test", manual={"title": "Manual"})
        store.save_search(idea, [self.repo])
        store.finish(run, "ok")
        sha = "b" * 40
        root = self.repo["url"].lower()
        store.save_project(dict(
            self.repo, full_name="acme/tool", url=root, activity_at="2026-01-04",
            activity="New commit", activity_url=root + "/commit/" + sha,
        ))
        (candidate,) = store.deployment_candidates([self.repo["full_name"]])
        self.assertEqual(candidate["sha"], sha)
