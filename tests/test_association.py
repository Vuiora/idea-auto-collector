"""Offline checks for RepoSim4Py comparisons and Crossref candidate ranking."""

import math
import os
import unittest
from unittest.mock import patch

from idea_collector import association, github, literature, model, reposim

SHA = "a" * 40
NAME = "demo/tasks"
REF = "demo/reference"


def project(name):
    url = f"https://github.com/{name}/commit/{SHA}"
    return dict(
        full_name=name, description="Public project", ideas=["private note"],
        events=[dict(kind="commit", url=url, text="commit subject")],
    )


class LocalComparisonTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(
            projects=[NAME], brief="My private brief",
            modules=[dict(name="Docs", terms=["docs"]), dict(name="Tasks", terms=["tasks"])],
        )
        self.item = project(NAME)
        for method in ("_router_profile", "_responses"):
            guard = patch.object(model, method, side_effect=AssertionError("Cloud path used"))
            guard.start()
            self.addCleanup(guard.stop)
        snapshot = patch.object(github, "public_snapshot", return_value={})
        self.snapshot = snapshot.start()
        self.addCleanup(snapshot.stop)
        encoder = patch.object(reposim, "embed", side_effect=self.encode)
        self.embed = encoder.start()
        self.addCleanup(encoder.stop)

    @staticmethod
    def encode(texts):
        return [[0, 1] if "docs" in text else [1, 0] for text in texts]

    @patch.dict(os.environ, OPENROUTER_API_KEY="", OPENAI_API_KEY="")
    def test_default_is_local_and_pools_each_view_before_concatenation(self):
        self.snapshot.return_value = {
            "tasks.py": 'def run():\n    """docs"""\n    return 1',
            "requirements.txt": "package==1",
            "README.md": "tasks\ndocs",
        }
        result = model.analyze_modules(self.data, [self.item])
        self.snapshot.assert_called_once_with(NAME, SHA)
        self.assertEqual(result["provider"], "RepoSim4Py")
        comparison = result["comparisons"][NAME]
        self.assertEqual(comparison["commit"], self.item["events"][0]["url"])
        self.assertEqual(comparison["evidence"], "snapshot")
        self.assertEqual(comparison["samples"], dict(code=1, doc=1, requirement=1, readme=2))
        # The README mean is [0.5, 0.5]. Its norm affects the concatenated score.
        self.assertAlmostEqual(comparison["views"]["readme"], 1 / math.sqrt(2))
        self.assertAlmostEqual(comparison["score"], 2.5 / math.sqrt(14))
        self.assertEqual([m["name"] for m in result["results"][NAME]], ["Tasks", "Docs"])
        self.assertNotIn("private note", str(self.embed.call_args_list))
        self.assertNotIn("private note", str(result))

    def test_untracked_ids_or_invalid_inputs_rejected_before_local_or_remote_work(self):
        for changes in (
            dict(projects=["other/repo"]), dict(reference="other/repo"),
            dict(projects=[NAME, NAME]), dict(brief=42), dict(modules=[]),
            dict(kind="paper", papers=["10.1234/unknown"]),
            dict(kind="paper", papers=["10.1234/known"], reference=NAME),
        ):
            items = [dict(doi="10.1234/known")] if "papers" in changes else [self.item]
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                model.analyze_modules(dict(self.data, **changes), items)
        self.snapshot.assert_not_called()
        self.embed.assert_not_called()

    def test_encoder_failure_never_falls_back_to_cloud_or_fetches_snapshots(self):
        self.embed.side_effect = reposim.RepoSimUnavailable("offline")
        with self.assertRaisesRegex(RuntimeError, "offline"):
            model.analyze_modules(self.data, [self.item], router_key="sk-or-test")
        self.snapshot.assert_not_called()

    def test_missing_brief_vector_is_not_replaced_by_the_last_module(self):
        self.embed.side_effect = [[[0, 1], [1, 0]], [[1, 0]]]
        with self.assertRaises(reposim.RepoSimUnavailable):
            model.analyze_modules(self.data, [self.item])
        self.snapshot.assert_not_called()

    def test_incomplete_snapshot_batch_cannot_produce_a_partial_view_score(self):
        self.snapshot.return_value = {"README.md": "tasks\ndocs"}
        self.embed.side_effect = [[[0, 1], [1, 0], [1, 0]], [[1, 0]]]
        with self.assertRaises(reposim.RepoSimUnavailable):
            model.analyze_modules(self.data, [self.item])

    def test_paper_vectors_must_match_the_module_batch(self):
        paper = dict(doi="10.1234/a", title="Tasks")
        data = dict(kind="paper", papers=[paper["doi"]], modules=self.data["modules"])
        for output in ([], [[1]], [[1, 0], [1, 0]]):
            with self.subTest(output=output), self.assertRaises(reposim.RepoSimUnavailable):
                self.embed.side_effect = [[[0, 1], [1, 0]], output]
                model.analyze_modules(data, [paper])

    def test_missing_or_invalid_snapshot_uses_only_project_metadata(self):
        self.item["events"] = [
            project("wrong/owner")["events"][0],
            dict(kind="commit", url=f"https://github.com/{NAME}/commit/main"),
        ]
        result = model.analyze_modules(self.data, [self.item])
        self.snapshot.assert_not_called()
        self.assertEqual(result["comparisons"][NAME]["fallback"], "no_commit")
        self.snapshot.side_effect = RuntimeError("GitHub unavailable")
        result = model.analyze_modules(self.data, [project(NAME)])
        comparison = result["comparisons"][NAME]
        self.assertEqual(comparison["fallback"], "unavailable")
        self.assertEqual(comparison["evidence"], "repository")
        self.assertFalse(comparison["views"])
        self.assertIsNone(comparison["commit"])

    def test_latest_activity_commit_is_valid_snapshot_when_history_has_no_event(self):
        self.item["events"] = []
        self.item["activity_url"] = f"https://github.com/{NAME}/commit/{SHA}"
        self.snapshot.return_value = {"README.md": "tasks"}
        result = model.analyze_modules(self.data, [self.item])
        self.snapshot.assert_called_once_with(NAME, SHA)
        self.assertEqual(result["comparisons"][NAME]["commit"], self.item["activity_url"])
        self.assertEqual(result["comparisons"][NAME]["evidence"], "snapshot")

    def test_tracked_reference_zero_pads_missing_views_and_marks_disjoint_evidence(self):
        files = {
            REF: {"README.md": "tasks"},
            NAME: {"README.md": "tasks", "tasks.py": "def run(): pass"},
            "demo/lib": {"lib.py": "def call(): pass"},
        }
        self.snapshot.side_effect = lambda name, sha: files[name]
        data = dict(self.data, reference=REF, projects=[NAME, "demo/lib"])
        result = model.analyze_modules(data, [project(name) for name in files])
        comparison = result["comparisons"][NAME]
        self.assertEqual(comparison["reference"], project(REF)["events"][0]["url"])
        self.assertEqual(comparison["evidence"], "pair")
        self.assertEqual(comparison["views"], {"readme": 1})
        self.assertAlmostEqual(comparison["score"], 1 / math.sqrt(2))
        self.assertIsNone(result["comparisons"]["demo/lib"]["score"])
        self.assertEqual(result["comparisons"]["demo/lib"]["level"], -1)
        self.assertEqual(result["results"]["demo/lib"], [])

    def test_reference_never_compares_missing_samples_to_repository_metadata(self):
        self.snapshot.side_effect = lambda name, sha: {"README.md": "docs"} if name == REF else {}
        result = model.analyze_modules(dict(self.data, reference=REF), [project(REF), self.item])
        comparison = result["comparisons"][NAME]
        self.assertEqual(comparison["fallback"], "no_views")
        self.assertIsNone(comparison["score"])
        self.assertEqual(result["results"][NAME], [])
        self.assertNotIn("Public project", str(self.embed.call_args_list))

    def test_invalid_activity_permalink_skips_to_a_valid_commit(self):
        self.item["activity_url"] = f"https://github.com/{NAME}/commit/other/commit/{SHA}"
        self.snapshot.return_value = {"README.md": "tasks"}
        result = model.analyze_modules(self.data, [self.item])
        self.snapshot.assert_called_once_with(NAME, SHA)
        self.assertEqual(result["comparisons"][NAME]["commit"], self.item["events"][0]["url"])

    def test_papers_use_title_and_optional_abstract_without_other_fields(self):
        papers = [
            dict(doi="10.1234/a", title="One", abstract="", authors="not needed"),
            dict(doi="10.1234/b", title="Two", abstract="docs", ideas=["private note"]),
        ]
        data = dict(kind="paper", papers=[p["doi"] for p in papers], modules=self.data["modules"])
        result = model.analyze_modules(data, papers, router_key="sk-or-test")
        a, b = (result["comparisons"][p["doi"]] for p in papers)
        self.assertEqual((a["evidence"], b["evidence"]), ("title", "abstract"))
        self.assertEqual((a["external"], b["external"]), ("One", "Two\ndocs"))
        self.assertAlmostEqual(b["score"], 1 / math.sqrt(2))
        self.assertEqual(result["results"]["10.1234/b"][0]["name"], "Docs")
        for value in ("not needed", "private note", "sk-or-test"):
            self.assertNotIn(value, str(self.embed.call_args_list) + str(result))
        self.snapshot.assert_not_called()


class RankingTests(unittest.TestCase):
    @patch.object(reposim, "embed")
    def test_malformed_batch_preserves_source_order_without_partial_scores(self, embed):
        for papers in (False, True):
            records = [dict(title=t) if papers else project(t) for t in ("a/one", "a/two")]
            for vectors in (None, [], [[1, 0], [0, 1]], [[1, 0], [0, 1], [1]],
                            [[1, 0], None, [1, 0]]):
                with self.subTest(papers=papers, vectors=vectors):
                    embed.return_value = vectors
                    result = association.rerank("tasks", records, papers=papers)
                    self.assertEqual(result, records)
                    self.assertTrue(all("similarity" not in item for item in records))
                    with self.assertRaises(reposim.RepoSimUnavailable):
                        association.score_saved("tasks", records, papers=papers)

    @patch.object(literature, "_get")
    @patch.object(reposim, "embed")
    def test_crossref_filters_then_reranks_before_limiting(self, embed, get):
        def work(suffix, title, abstract=""):
            return {
                "DOI": "10.1234/" + suffix, "title": [title], "abstract": abstract,
                "published": {"date-parts": [[2024]]}, "type": "journal-article",
            }

        get.return_value = {"message": {"items": [
            work("a", "Task planning systems"), work("b", "Unrelated topic"),
            work("c", "Task planning software", "Better fit"), work("d", "Task planning systems"),
        ]}}
        embed.return_value = [[1, 0], [0, 1], [1, 0]]
        (best,) = literature.search_papers("task planning language:python", limit=1)
        embed.assert_called_once_with([
            "task planning", "Task planning systems", "Task planning software\nBetter fit",
        ])
        self.assertEqual(best["doi"], "10.1234/c")
        self.assertEqual(best["similarity"], dict(score=1, basis="abstract"))
        embed.side_effect = reposim.RepoSimUnavailable("offline")
        (first,) = literature.search_papers("task planning", limit=1)
        self.assertEqual(first["doi"], "10.1234/a")
        self.assertNotIn("similarity", first)

    @patch.object(reposim, "embed", return_value=[[1, 0], [-1, 0], [0, 1], [0, 2]])
    def test_cosine_keeps_sign_zero_and_tie_order_without_mutating_inputs(self, embed):
        papers = [dict(title=t) for t in ("A", "B", "C")]
        result = association.rerank("test", papers, papers=True)
        self.assertEqual([p["title"] for p in result], ["B", "C", "A"])
        self.assertEqual([p["similarity"]["score"] for p in result], [0, 0, -1])
        self.assertTrue(all(p["similarity"]["basis"] == "title" for p in result))
        self.assertTrue(all("similarity" not in p for p in papers))
