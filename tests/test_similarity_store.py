"""Offline checks for RepoSim4Py scores on existing idea links."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from idea_collector import association, reposim
from idea_collector.store import Radar


class SimilarityStoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "scores.sqlite3"
        self.store = Radar(self.path, seed=False)
        self.project = dict(
            full_name="Demo/Tool", url="https://github.com/Demo/Tool", description="Tools",
            stars=5, language="Python", pushed_at="", archived=False,
        )
        self.paper = dict(doi="10.1234/Lab", title="Tools", published="2025")
        self.ids = []
        for title in ("workflow", "analysis"):
            run, idea = self.store.start("录入", manual={"title": title})
            self.store.finish(run, "ok")
            self.ids.append(idea)

    def save(self, idea, score, query=None):
        project = dict(self.project, similarity=dict(score=score, basis="repository"))
        paper = dict(self.paper, similarity=dict(score=score, basis="title"))
        self.store.save_search(idea, [project], query=query)
        self.store.save_paper_search(idea, [paper], query=query)

    def test_score_is_local_to_one_idea_and_survives_unscored_refresh(self):
        first, second = self.ids
        self.save(first, 0.2)
        self.save(second, -0.4)
        self.save(first, 0)
        self.store.save_search(first, [], "offline")
        self.store.save_paper_search(first, [])
        self.store.save_project(self.project)
        self.store.save_paper(self.paper)
        state = Radar(self.path, seed=False).state()
        for key, basis in (("projects", "repository"), ("papers", "title")):
            (item,) = state[key]
            self.assertEqual(item["ideas"], [second, first])
            self.assertEqual(item["similarities"], {
                str(first): dict(score=0.0, basis=basis),
                str(second): dict(score=-0.4, basis=basis),
            })
            self.assertNotIn("similarities", self.store.assistant_state()[key][0])

    def test_query_change_clears_only_its_scores_and_rejects_late_results(self):
        first, second = self.ids
        self.save(first, 0.4)
        self.save(second, 0.8)
        self.store.set_stage("project", "demo/tool", "调研中")
        run, _ = self.store.start("重新检索", first, query="changed")
        self.save(first, 0.9, query="workflow")
        state = self.store.state()
        for key in ("projects", "papers"):
            (item,) = state[key]
            self.assertEqual(item["ideas"], [second, first])
            self.assertEqual(list(item["similarities"]), [str(second)])
        self.assertEqual(state["projects"][0]["stage"], "调研中")
        self.save(first, 0.3, query="changed")
        self.store.finish(run, "ok")
        self.store.start("重新检索", first, query="changed")
        for key in ("projects", "papers"):
            (item,) = self.store.state()[key]
            self.assertEqual(item["similarities"][str(first)]["score"], 0.3)

    def test_search_status_belongs_to_the_current_keywords(self):
        first, second = self.ids
        for idea in self.ids:
            self.store.save_search(idea, [], "GitHub offline")
            self.store.save_paper_search(idea, [], "Crossref offline")

        def status():
            fields = ("searched", "error", "paper_searched", "paper_error")
            return {i["id"]: tuple(i[k] for k in fields) for i in self.store.state()["ideas"]}

        before = status()
        self.assertTrue(all(before[first]))
        run, _ = self.store.start("重新检索", first, query="workflow")
        self.assertEqual(status(), before)
        self.store.finish(run, "ok")
        self.store.start("重新检索", first, query="changed")
        self.store.save_search(first, [], "late error", query="workflow")
        self.store.save_paper_search(first, [], "late error", query="workflow")
        self.assertEqual(status(), {first: (None,) * 4, second: before[second]})

    def test_legacy_links_remain_unscored_and_invalid_scores_roll_back(self):
        first, second = self.ids
        self.store.save_search(first, [self.project])
        self.store.save_paper_search(first, [self.paper])
        for score in (True, float("nan"), float("inf"), -1.01):
            with self.subTest(score=score), self.assertRaises(ValueError):
                self.save(second, score)
        invalid = dict(self.paper, similarity=dict(score=0.5, basis="repository"))
        with self.assertRaises(ValueError):
            self.store.save_paper_search(second, [invalid])
        for key in ("projects", "papers"):
            (item,) = self.store.state()[key]
            self.assertEqual(item["ideas"], [first])
            self.assertNotIn("similarities", item)

    @patch.object(reposim, "embed", return_value=[[1, 0], [1, 0]])
    def test_offline_upgrade_only_fills_missing_scores_once(self, embed):
        first, second = self.ids
        self.save(first, 0.4)
        run, _ = self.store.start("重新检索", second, query="tools language:Python")
        self.store.save_search(second, [self.project])
        self.store.save_paper_search(second, [self.paper])
        self.store.finish(run, "ok")
        self.store.set_stage("paper", self.paper["doi"], "验证中")
        before = self.store.state()
        counts = self.store.fill_missing_similarities(association.score_saved)
        self.assertEqual(counts, dict(project=1, paper=1))
        self.assertEqual(embed.call_args_list[0].args[0], ["tools", "Demo/Tool\nTools"])
        self.assertEqual(embed.call_args_list[1].args[0], ["tools", "Tools"])
        after = self.store.state()
        self.assertEqual(after.pop("board_revision"), before.pop("board_revision") + 1)
        for key in ("projects", "papers"):
            scores = after[key][0]["similarities"]
            self.assertEqual(scores.pop(str(second))["score"], 1)
        self.assertEqual(after, before)
        self.assertEqual(self.store.fill_missing_similarities(association.score_saved), dict(project=0, paper=0))
        self.assertEqual(embed.call_count, 2)

    def test_offline_upgrade_discards_partial_scores_on_failure_or_concurrent_edit(self):
        first = self.ids[0]
        self.store.save_search(first, [self.project])
        self.store.save_paper_search(first, [self.paper])
        with patch.object(reposim, "embed", side_effect=[[[1], [1]], reposim.RepoSimUnavailable("offline")]):
            with self.assertRaisesRegex(reposim.RepoSimUnavailable, "offline"):
                self.store.fill_missing_similarities(association.score_saved)

        def edit(query, records, *, papers):
            if papers:
                self.store.start("重新检索", first, query="changed")
            return association.score_saved(query, records, papers=papers)

        with patch.object(reposim, "embed", return_value=[[1], [1]]):
            with self.assertRaisesRegex(RuntimeError, "有更新"):
                self.store.fill_missing_similarities(edit)
        state = self.store.state()
        for key in ("projects", "papers"):
            self.assertNotIn("similarities", state[key][0])
