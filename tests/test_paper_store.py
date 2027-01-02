"""Offline storage tests for DOI-keyed literature records."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch

from idea_collector.store import SCHEMA, Radar


def idea_item():
    return {
        "title": "跟踪研究进展",
        "detail": "收集公开论文并比较验证方向。",
        "category": "技术研究",
        "query": "research workflow",
    }


def paper_item(**changes):
    paper = {
        "doi": "10.1234/Example.A",
        "title": "<b>Offline evaluation</b>",
        "authors": "Ada Example; Ben Example",
        "venue": "Journal of Testing",
        "abstract": "<p>Compare repeatable tests.</p>",
        "type": "journal-article",
        "published": "2024-03",
        "deposited": "2024-04-05",
        "citations": 3,
    }
    paper.update(changes)
    return paper


def ai_item(**changes):
    item = {
        "title": "追踪公开论文进展",
        "detail": "根据公开论文的变化安排离线验证。",
        "category": "技术研究",
        "query": "offline evaluation",
        "source_url": "https://doi.org/10.1234/EXAMPLE.A",
        "source_date": date.today().isoformat(),
    }
    item.update(changes)
    return item


class PaperStoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "papers.sqlite3"
        self.store = Radar(self.path, seed=False)
        run, self.idea_id = self.store.start("录入灵感", manual=idea_item())
        self.store.finish(run, "saved")

    def test_save_search_creates_paper_match_history_and_sanitized_fields(self):
        self.store.save_paper_search(self.idea_id, [paper_item()])
        state = self.store.state()
        self.assertEqual(len(state["papers"]), 1)
        saved = state["papers"][0]
        self.assertEqual(saved["doi"], "10.1234/example.a")
        self.assertEqual(saved["url"], "https://doi.org/10.1234/example.a")
        self.assertEqual(saved["title"], "Offline evaluation")
        self.assertEqual(saved["abstract"], "Compare repeatable tests.")
        self.assertEqual(saved["published"], "2024-03")
        self.assertEqual(saved["deposited"], "2024-04-05")
        self.assertEqual(saved["citations"], 3)
        self.assertEqual(saved["stage"], "待评估")
        self.assertEqual(saved["ideas"], [self.idea_id])
        self.assertEqual(
            [(event["kind"], event["at"]) for event in saved["events"]],
            [("metadata", "2024-04-05"), ("published", "2024-03")],
        )
        self.assertTrue(saved["checked_at"])
        saved_idea = state["ideas"][0]
        self.assertTrue(saved_idea["paper_searched"])
        self.assertIsNone(saved_idea["paper_error"])

    def test_reference_snapshots_are_replaced_without_creating_external_papers(self):
        self.store.save_paper(
            paper_item(
                reference_dois=[
                    "10.1234/Referenced.B",
                    "10.1234/EXAMPLE.A",
                    "10.1234/Referenced.B",
                ]
            )
        )
        self.assertEqual(
            self.store.paper_references(),
            {"10.1234/example.a": ["10.1234/referenced.b"]},
        )
        self.assertEqual(len(self.store.state()["papers"]), 1)
        self.store.save_paper_search(self.idea_id, [paper_item()])
        self.store.save_paper(paper_item(deposited="2024-04-01", reference_dois=[]))
        self.assertEqual(
            Radar(self.path).paper_references(),
            {"10.1234/example.a": ["10.1234/referenced.b"]},
        )

        self.store.save_paper(paper_item(reference_dois=[]))
        self.assertEqual(self.store.paper_references(), {})

    def test_add_ai_links_existing_paper_and_preserves_source_urls(self):
        self.store.save_paper(paper_item())
        (ai_id,) = self.store.add_ai([ai_item()])
        state = self.store.state()
        self.assertEqual(state["ideas"][0]["source_url"], ai_item()["source_url"])
        self.assertEqual(state["papers"][0]["ideas"], [ai_id])
        repo_url = "https://github.com/acme/tool"
        self.store.save_project(
            {
                "full_name": "acme/tool",
                "url": repo_url,
                "description": "公开工具",
                "stars": 1,
                "language": "Python",
                "pushed_at": "2026-01-01T00:00:00Z",
                "archived": False,
            }
        )
        github_item = ai_item(
            title="追踪 GitHub 工具",
            source_url=repo_url + "/commit/" + "a" * 40,
        )
        (github_id,) = self.store.add_ai([github_item])
        state = self.store.state()
        saved_github = next(item for item in state["ideas"] if item["id"] == github_id)
        self.assertEqual(saved_github["source_url"], github_item["source_url"])
        project = state["projects"][0]
        self.assertEqual(project["ideas"], [github_id])
        self.assertEqual(state["papers"][0]["ideas"], [ai_id])
        self.store.add_ai(
            [
                ai_item(
                    title="非 DOI 网页",
                    source_url="https://example.org/10.1234/EXAMPLE.A",
                ),
                ai_item(
                    title="附加参数", source_url=ai_item()["source_url"] + "?query=foo"
                ),
            ]
        )
        self.assertEqual(self.store.state()["papers"][0]["ideas"], [ai_id])
        with self.assertRaises(ValueError):
            self.store.add_ai([ai_item(source_url="http://doi.org/10.1234/EXAMPLE.A")])

    def test_paper_save_and_search_link_existing_ai_doi_source(self):
        ai_id, other_id = self.store.add_ai(
            [
                ai_item(),
                ai_item(
                    title="另一项实验", source_url="https://dx.doi.org/10.1234/Test%23A"
                ),
            ]
        )
        self.assertEqual(self.store.state()["papers"], [])
        self.store.save_paper(paper_item())
        self.assertEqual(self.store.state()["papers"][0]["ideas"], [ai_id])
        self.store.save_paper_search(self.idea_id, [paper_item(doi="10.1234/test#a")])
        self.store.save_paper(paper_item(doi="10.1234/test#a"))
        first, second = self.store.state()["papers"]
        self.assertEqual(first["ideas"], [ai_id])
        self.assertEqual(second["ideas"], [other_id, self.idea_id])

    def test_doi_source_migration_associates_previous_records_once(self):
        db_path = self.path.with_name("before_doi_index.sqlite3")
        with closing(sqlite3.connect(db_path)) as db, db:
            db.executescript(SCHEMA)
            db.execute(
                """INSERT INTO papers(doi,url,title,authors,venue,abstract,type,published,checked_at)
                   VALUES('10.1234/example.a',?,'Test','','','','','2024','2025-01-01')""",
                ("https://doi.org/10.1234/example.a",),
            )
            db.executemany(
                """INSERT INTO ideas(title,title_key,detail,category,query,origin,created,source_url)
                   VALUES(?,?,'','技术研究','workflow research','AI','2025-01-01',?)""",
                [
                    ("已有", "existing", ai_item()["source_url"]),
                    ("随后收录", "future", "https://doi.org/10.1234/later"),
                ],
            )
        migrated = Radar(db_path, seed=False)
        self.assertEqual(migrated.state()["papers"][0]["ideas"], [1])
        with patch("idea_collector.store._index_paper_source") as index:
            reopened = Radar(db_path, seed=False)
            reopened.save_paper(paper_item(doi="10.1234/later"))
            index.assert_not_called()
        self.assertEqual(reopened.state()["papers"][1]["ideas"], [2])
        with reopened.connect() as db:
            plan = db.execute(
                "EXPLAIN QUERY PLAN SELECT id FROM ideas WHERE source_doi=?",
                ("10.1234/example.a",),
            ).fetchall()
        self.assertTrue(any("ideas_source_doi" in row["detail"] for row in plan))

    def test_repeated_sync_is_idempotent_and_citation_date_is_observation_date(self):
        self.store.save_paper_search(self.idea_id, [paper_item()])
        first = self.store.state()["papers"][0]
        with patch(
            "idea_collector.store.now", return_value="2026-12-30T09:10:11+08:00"
        ):
            self.store.save_paper(
                paper_item(
                    published="2024-03-15",
                    deposited="2024-04-06",
                    citations=5,
                )
            )
        saved = self.store.state()["papers"][0]
        self.assertEqual(saved["published"], "2024-03-15")
        self.assertEqual(saved["deposited"], "2024-04-06")
        self.assertEqual(saved["citations"], 5)
        self.assertEqual(len(saved["events"]), len(first["events"]) + 2)
        self.assertEqual(
            [(event["kind"], event["at"]) for event in saved["events"][:2]],
            [("citations", "2026-12-30"), ("metadata", "2024-04-06")],
        )
        self.store.save_paper_search(
            self.idea_id,
            [paper_item(published="2024-03", deposited="2024-04-06", citations=5)],
        )
        again = self.store.state()["papers"][0]
        self.assertEqual(again["published"], "2024-03-15")
        self.assertEqual(again["events"], saved["events"])
        self.assertEqual(again["events"][-1]["at"], "2024-03-15")

    def test_one_doi_has_one_history_and_multiple_idea_matches(self):
        first = paper_item(
            doi="https://doi.org/10.1234/Ex%23A", url="https://example.invalid/"
        )
        self.store.save_paper_search(self.idea_id, [first, first])
        self.store.set_stage("paper", "DOI:10.1234/ex#A", "验证中")
        run, second_id = self.store.start(
            "录入灵感", manual=dict(idea_item(), title="另一个研究方向")
        )
        self.store.finish(run, "saved")
        self.store.save_paper_search(second_id, [paper_item(doi="10.1234/EX#A")])
        (paper,) = self.store.state()["papers"]
        self.assertEqual(paper["doi"], "10.1234/ex#a")
        self.assertEqual(paper["url"], "https://doi.org/10.1234/ex%23a")
        self.assertEqual(paper["ideas"], [second_id, self.idea_id])
        self.assertEqual(paper["stage"], "验证中")
        self.assertEqual(len(paper["events"]), 2)
        self.assertTrue(all(e["url"] == paper["url"] for e in paper["events"]))

    def test_older_search_does_not_overwrite_newer_metadata_or_replay_events(self):
        original = paper_item()
        self.store.save_paper(original)
        newer = paper_item(
            title="Updated title",
            published="2024-03-15",
            deposited="2024-04-06",
            citations=7,
        )
        self.store.save_paper(newer)
        before = self.store.state()["papers"][0]
        self.store.save_paper_search(self.idea_id, [original])
        stale = self.store.state()["papers"][0]
        self.assertEqual(stale["ideas"], [self.idea_id])
        for field in ("deposited", "title", "published", "citations", "events"):
            self.assertEqual(stale[field], before[field])
        self.store.save_paper(newer)
        self.assertEqual(self.store.state()["papers"][0]["events"], before["events"])

    def test_partial_dates_become_more_precise_without_duplicating_events(self):
        for published, deposited in (
            ("2024", "2024"),
            ("2024-03", "2024-04"),
            ("2024-03-15", "2024-04-05"),
            ("2024", None),
        ):
            self.store.save_paper(paper_item(published=published, deposited=deposited))
        (paper,) = self.store.state()["papers"]
        self.assertEqual(paper["published"], "2024-03-15")
        self.assertEqual(paper["deposited"], "2024-04-05")
        self.assertEqual(
            [(e["kind"], e["at"]) for e in paper["events"]],
            [("metadata", "2024-04-05"), ("published", "2024-03-15")],
        )

    def test_less_precise_publication_correction_updates_the_single_event(self):
        original = paper_item(published="2024-03-15")
        self.store.save_paper_search(self.idea_id, [original])
        for day, incoming, expected in (
            ("06", "2024", "2024-03-15"),
            ("07", "2023", "2023"),
            ("08", "2023-03-15", "2023-03-15"),
            ("09", "2023-02", "2023-02"),
        ):
            with self.subTest(published=incoming):
                update = paper_item(
                    published=incoming, deposited=f"2024-04-{day}", citations=5
                )
                self.store.save_paper(update)
                self.store.save_paper_search(self.idea_id, [update, original])
                (paper,) = self.store.state()["papers"]
                self.assertEqual(paper["published"], expected)
                self.assertEqual(
                    [e["at"] for e in paper["events"] if e["kind"] == "published"],
                    [expected],
                )
                self.assertEqual(paper["citations"], 5)
                self.assertEqual(
                    sum(e["kind"] == "citations" for e in paper["events"]), 1
                )

    def test_same_day_repeated_citation_changes_keep_latest_count_and_unique_events(
        self,
    ):
        with patch(
            "idea_collector.store.now", return_value="2026-12-30T09:10:11+08:00"
        ):
            for count in (3, 5, 3, 5, 5, None):
                self.store.save_paper(paper_item(citations=count))
        (paper,) = self.store.state()["papers"]
        self.assertEqual(paper["citations"], 5)
        changes = [e for e in paper["events"] if e["kind"] == "citations"]
        self.assertEqual(len(changes), 2)
        self.assertIn("3 → 5", changes[0]["text"])
        self.assertIn("5 → 3", changes[1]["text"])
        self.assertTrue(all(e["at"] == "2026-12-30" for e in changes))

    def test_search_error_does_not_clear_old_papers_or_follow_up_stage(self):
        self.store.save_paper_search(self.idea_id, [paper_item()])
        self.store.set_stage("idea", self.idea_id, "验证中")
        self.store.save_paper_search(self.idea_id, [], "Crossref 暂时不可用")
        state = self.store.state()
        self.assertEqual(len(state["papers"]), 1)
        self.assertEqual(state["papers"][0]["ideas"], [self.idea_id])
        self.assertEqual(state["ideas"][0]["stage"], "验证中")
        self.assertEqual(state["ideas"][0]["paper_error"], "Crossref 暂时不可用")
        self.assertTrue(state["ideas"][0]["paper_searched"])

    def test_paper_stage_and_assistant_state(self):
        self.store.save_paper(paper_item(citations=None))
        moved = self.store.set_stage("paper", "10.1234/EXAMPLE.A", "已采纳")
        self.assertEqual(moved["board_revision"], 1)
        paper = self.store.state()["papers"][0]
        self.assertEqual(paper["stage"], "已采纳")
        safe = self.store.assistant_state()
        self.assertIn("papers", safe)
        self.assertNotIn("query", safe["ideas"][0])
        self.assertIsInstance(safe["ideas"][0]["paper_error"], bool)

    def test_invalid_batch_rolls_back_without_touching_idea_or_paper(self):
        for invalid in (
            {"doi": "not-a-doi"},
            {"doi": "https://example.com/10.1234/abc"},
            {"doi": "https://doi.org/10.1234/abc?secret=value"},
            {"published": "2024-02-30"},
            {"deposited": "2024-13"},
            {"published": "0000"},
            {"title": "<b></b>"},
            {"citations": -1},
            {"citations": True},
            {"citations": 2**63},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.store.save_paper_search(
                    self.idea_id, [paper_item(), paper_item(**invalid)]
                )
        state = self.store.state()
        self.assertEqual(state["papers"], [])
        self.assertIsNone(state["ideas"][0]["paper_searched"])
        self.assertIsNone(state["ideas"][0]["paper_error"])

    def test_legacy_database_migrates_without_data_loss(self):
        old = self.path.with_name("legacy.sqlite3")
        with closing(sqlite3.connect(old)) as db, db:
            db.executescript(SCHEMA.split("CREATE TABLE IF NOT EXISTS papers")[0])
            db.execute(
                "INSERT INTO ideas(id,title,title_key,detail,category,query,origin,created) "
                "VALUES(1,'旧灵感','旧灵感','旧描述','技术研究','old query','手动','2026-01-01')"
            )
        migrated = Radar(old, seed=False)
        state = migrated.state()
        self.assertEqual(state["ideas"][0]["title"], "旧灵感")
        self.assertIsNone(state["ideas"][0]["paper_searched"])
        self.assertEqual(state["papers"], [])
        with migrated.connect() as db:
            self.assertIn(
                "paper_searched",
                {row["name"] for row in db.execute("PRAGMA table_info(ideas)")},
            )
            self.assertIn(
                "stage",
                {row["name"] for row in db.execute("PRAGMA table_info(papers)")},
            )


if __name__ == "__main__":
    unittest.main()
