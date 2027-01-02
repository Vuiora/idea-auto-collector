import hashlib
import io
import unittest
from unittest.mock import patch

from idea_collector import github, reposim

REPO = {"full_name": "example/collector", "private": False, "visibility": "public"}
SHA = "a" * 40


def blob(path, data=b"x", mode="100644"):
    checksum = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False)
    return dict(path=path, size=len(data), mode=mode, sha=checksum.hexdigest(), type="blob")


class SnapshotTests(unittest.TestCase):
    def tearDown(self):
        github._snapshot_files.cache_clear()

    @patch.object(github, "_get")
    @patch.object(reposim, "embed")
    def test_search_scores_all_valid_candidates_before_fetching_one_history(self, embed, get):
        other = dict(REPO, full_name="other/repo", description="Workflow automations")
        get.side_effect = [{"items": [dict(REPO, private=True), REPO, other]}, []]
        embed.return_value = [[1, 0], [0, 1], [1, 0]]
        (result,) = github.search_projects("工作流", limit=1)
        texts = embed.call_args.args[0]
        self.assertEqual(len(texts), 3)
        self.assertEqual(texts[0], "workflow")
        self.assertEqual(result["full_name"], "other/repo")
        self.assertEqual(result["similarity"]["score"], 1)
        self.assertEqual(result["similarity"]["basis"], "repository")
        self.assertEqual(get.call_count, 2)
        get.assert_called_with("repos/other/repo/commits?per_page=30")

    @patch.object(github, "_get")
    @patch.object(reposim, "embed", side_effect=reposim.RepoSimUnavailable("offline"))
    def test_search_falls_back_to_previous_order_without_inventing_scores(self, embed, get):
        other = dict(REPO, full_name="other/repo", description="Workflow automations")
        get.side_effect = [{"items": [REPO, other]}, []]
        (result,) = github.search_projects("workflow", limit=1)
        embed.assert_called_once()
        self.assertEqual(result["full_name"], REPO["full_name"])
        self.assertNotIn("similarity", result)
        self.assertEqual(get.call_count, 2)

    @patch.object(github, "_get")
    @patch.object(github, "urlopen")
    def test_snapshot_is_pinned_and_only_reads_small_text_views(self, urlopen, get):
        data = {
            "README.md": b"readme text\n",
            "src/collector.py": b"x = 1\npass\n",
            "requirements.txt": b"abc==0.1",
        }
        tree = [blob(k, v) for k, v in data.items()] + [
            blob("../outside.py"), blob("link.py", mode="120000"), blob("image.png"),
            blob("large.py", b"x" * 200_000), blob(".git/bad.py"), blob("bad.py"),
        ]
        get.side_effect = [REPO, {"tree": tree}, REPO, dict(REPO, private=True)]

        def fetch(request, timeout):
            self.assertGreater(timeout, 0)
            self.assertFalse(request.has_header("Authorization"))
            base = f"https://raw.githubusercontent.com/example/collector/{SHA}/"
            self.assertTrue(request.full_url.startswith(base))
            return io.BytesIO(data.get(request.full_url[len(base):], b"y"))

        urlopen.side_effect = fetch
        expected = {k: v.decode() for k, v in data.items()}
        result = github.public_snapshot("example/collector", SHA)
        self.assertEqual(result, expected)
        result.clear()
        self.assertEqual(github.public_snapshot("example/collector", SHA), expected)
        with self.assertRaisesRegex(RuntimeError, "公开"):
            github.public_snapshot("example/collector", SHA)
        self.assertEqual(
            get.call_args_list[1].args[0],
            f"repos/example/collector/git/trees/{SHA}?recursive=1",
        )
        self.assertEqual(urlopen.call_count, 4)

    @patch.object(github, "_get")
    @patch.object(github, "urlopen")
    def test_truncated_tree_is_not_cached_as_the_commit_sample(self, urlopen, get):
        partial = {"tree": [blob("README.md")], "truncated": True}
        complete = {"tree": [blob("README.md"), blob("main.py")], "truncated": False}
        get.side_effect = [REPO, partial, REPO, complete]
        urlopen.side_effect = lambda *args, **kwargs: io.BytesIO(b"x")
        self.assertEqual(github.public_snapshot(REPO["full_name"], SHA), {"README.md": "x"})
        self.assertEqual(
            github.public_snapshot(REPO["full_name"], SHA),
            {"README.md": "x", "main.py": "x"},
        )

    @patch.object(github, "_get")
    @patch.object(github, "urlopen")
    def test_retry_partial_download_then_cache_only_the_recovered_sample(self, urlopen, get):
        listing = {"tree": [blob("README.md"), blob("main.py")]}
        get.side_effect = [REPO, listing] * 3 + [REPO, dict(REPO, private=True)]
        attempts = 0

        def fetch(request, timeout):
            nonlocal attempts
            if request.full_url.endswith("/main.py"):
                attempts += 1
                if attempts == 1:
                    raise TimeoutError("temporary outage")
                if attempts == 2:
                    return io.BytesIO(b"")  # Short read without a transport exception.
            return io.BytesIO(b"x")

        urlopen.side_effect = fetch
        name = REPO["full_name"]
        self.assertEqual(github.public_snapshot(name, SHA), {"README.md": "x"})
        self.assertEqual(github.public_snapshot(name, SHA), {"README.md": "x"})
        expected = {"README.md": "x", "main.py": "x"}
        self.assertEqual(github.public_snapshot(name, SHA), expected)
        self.assertEqual(github.public_snapshot(name, SHA), expected)
        self.assertEqual(attempts, 3)
        with self.assertRaisesRegex(RuntimeError, "公开"):
            github.public_snapshot(name, SHA)

    def test_snapshot_rejects_non_pinned_commit_identifiers(self):
        with patch.object(github, "_get") as get:
            for sha in ("A" * 40, "a" * 39, "../" + "a" * 37):
                with self.assertRaisesRegex(RuntimeError, "提交标识无效"):
                    github.public_snapshot("example/collector", sha)
            get.assert_not_called()

    @patch.object(github, "_get", side_effect=[REPO, {}])
    def test_snapshot_fails_when_tree_cannot_be_read(self, get):
        with self.assertRaisesRegex(RuntimeError, "文件列表"):
            github.public_snapshot("example/collector", SHA)
