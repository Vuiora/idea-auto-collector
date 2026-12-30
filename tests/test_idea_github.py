"""GitHub discovery and activity tests, with no credentials or network required."""

import io
import os
import unittest
from datetime import datetime, timezone
from subprocess import CompletedProcess
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from idea_collector import github

REPO = {
    "full_name": "example/collector",
    "visibility": "public",
    "private": False,
    "archived": False,
    "stargazers_count": 12,
    "pushed_at": "2026-01-03T00:00:00Z",
}
COMMITS = [
    {
        "sha": "a" * 40,
        "commit": {
            "committer": {"date": "2026-01-01T00:00:00Z"},
            "message": "Add workflow support\n\nDetailed explanation.",
        },
    }
]


class ProjectTests(unittest.TestCase):
    def test_generic_phrases_keep_specific_search_terms(self):
        for source, expected in (
            ("工作流自动化", "workflow automation"),
            ("产品设计", "product design"),
            ("项目管理", "project management"),
            ("用户反馈", "user feedback"),
            ("项目管理，团队协作", "project management team collaboration"),
            ("如何减少部署时的重复工作？", "deployment"),
            (
                "工作流自动化 Workflow language:Python stars:>50",
                "workflow automation language:Python stars:>50",
            ),
            ('"project management" org:example', '"project management" org:example'),
            ("未收录的专有名词", "未收录的专有名词"),
        ):
            with self.subTest(source=source):
                self.assertEqual(github._keywords(source), expected)

    @patch.object(github, "_get")
    def test_chinese_search_private_filter_and_evidence(self, get):
        get.side_effect = [
            {
                "items": [
                    dict(REPO, private=True),
                    dict(REPO, visibility="internal"),
                    dict(REPO, archived=True),
                    dict(
                        REPO, full_name="example/old", pushed_at="2019-01-01T00:00:00Z"
                    ),
                    dict(
                        REPO,
                        pushed_at=datetime.now(timezone.utc).strftime(
                            "%Y-%m-%dT%H:%M:%SZ"
                        ),
                    ),
                ]
            },
            COMMITS,
        ]
        (project,) = github.search_projects("产品设计，用户体验，技术研究", 1)
        query = parse_qs(urlsplit(get.call_args_list[0].args[0]).query)["q"][0]
        self.assertCountEqual(
            query.split(),
            [
                "product",
                "design",
                "user",
                "experience",
                "software",
                "is:public",
                "archived:false",
            ],
        )
        self.assertEqual(get.call_count, 2)
        self.assertEqual(project["full_name"], "example/collector")
        self.assertEqual(project["stars"], 12)
        self.assertEqual(project["activity"], "Add workflow support")
        self.assertEqual(project["activity_at"], "2026-01-01T00:00:00Z")
        self.assertEqual(project["events"], [])
        self.assertEqual(
            project["activity_url"],
            "https://github.com/example/collector/commit/" + "a" * 40,
        )

    @patch.object(github, "_get")
    def test_history_uses_one_page_and_distributes_distinct_dates(self, get):
        commits = [
            {
                "sha": f"{day:040x}",
                "commit": {
                    "committer": {"date": f"2026-01-{day:02d}T03:04:05Z"},
                    "message": f"Day {day}\n\nFull message",
                },
            }
            for day in [31, 31, 30, 30, 29, 28, 26, 20, 15, 11, 7, 1]
        ]
        commits.insert(2, {"sha": "invalid"})
        get.side_effect = [{"items": [REPO]}, commits]
        (project,) = github.search_projects("automation", 1)
        self.assertEqual(get.call_count, 2)
        get.assert_called_with("repos/example/collector/commits?per_page=30")
        self.assertEqual(project["activity"], "Day 31")
        events = project["events"]
        dates = [event["at"] for event in events]
        self.assertEqual(len(events), 5)
        self.assertEqual(dates, sorted(set(dates), reverse=True))
        self.assertNotIn("2026-01-31", dates)
        self.assertIn("2026-01-15", dates)
        self.assertEqual(
            events[-1],
            {
                "at": "2026-01-01",
                "text": "Day 1",
                "url": f"https://github.com/example/collector/commit/{1:040x}",
            },
        )

    @patch.object(github, "_get")
    def test_history_is_empty_on_quota_exhaustion(self, get):
        get.side_effect = [{"items": [REPO]}, RuntimeError("quota")]
        (project,) = github.search_projects("automation", 1)
        self.assertEqual(project["events"], [])
        self.assertEqual(project["activity_url"], project["url"])

    @patch.object(github, "_get")
    def test_fallbacks_never_invent_commits_or_release(self, get):
        for empty in ([], RuntimeError("rate limit")):
            get.side_effect = [dict(REPO, archived=True), empty, RuntimeError("404")]
            project = github.refresh_project("example/collector")
            self.assertTrue(project["archived"])
            self.assertEqual(project["activity"], "最近推送于 2026-01-03")
            self.assertEqual(project["activity_at"], project["pushed_at"])
            self.assertEqual(project["activity_url"], project["url"])
            self.assertIsNone(project["release"])

    @patch.object(github, "_get")
    def test_published_release(self, get):
        release = {
            "tag_name": "v1.2",
            "name": "Stable",
            "published_at": "2026-01-02T03:04:05Z",
        }
        get.side_effect = [REPO, COMMITS, release]
        self.assertEqual(
            github.refresh_project("example/collector")["release"],
            {
                "text": "v1.2 Stable",
                "at": "2026-01-02",
                "url": "https://github.com/example/collector/releases/tag/v1.2",
            },
        )
        self.assertEqual(
            get.call_args_list[1].args, ("repos/example/collector/commits?per_page=1",)
        )
        get.side_effect = [REPO, COMMITS, dict(release, prerelease=True)]
        self.assertIsNone(github.refresh_project("example/collector")["release"])

    @patch.object(github, "_get")
    def test_reject_invalid_input_and_private_repository(self, get):
        for name in (
            "http://example.com/repo",
            "a/..",
            "a/b?x",
            "a/b/c",
            "a/b#fragment",
        ):
            with self.assertRaises(RuntimeError):
                github.refresh_project(name)
        for query in (
            " ",
            "is:private",
            "x" * 221,
            "项目管理 -is:public",
            "工作流 visibility:internal",
        ):
            with self.assertRaises(RuntimeError):
                github.search_projects(query)
        get.assert_not_called()
        get.return_value = dict(REPO, private=True)
        with self.assertRaisesRegex(RuntimeError, "公开"):
            github.refresh_project("example/collector")
        get.assert_called_once()

    @patch.dict(os.environ, GITHUB_TOKEN="placeholder")
    @patch.object(github, "_logged_in_cli")
    @patch.object(github, "urlopen")
    def test_explicit_token_is_not_forwarded_to_redirects(self, urlopen, cli):
        urlopen.return_value = io.BytesIO(b'{"items":[]}')
        self.assertEqual(github.search_projects("automation"), [])
        cli.assert_not_called()
        request = urlopen.call_args.args[0]
        self.assertEqual(request.host, "api.github.com")
        self.assertNotIn("Authorization", request.headers)
        self.assertEqual(
            request.unredirected_hdrs["Authorization"], "Bearer placeholder"
        )

    @patch.dict(os.environ, GITHUB_TOKEN="")
    @patch.object(github, "_logged_in_cli", return_value="gh")
    @patch.object(github.subprocess, "run")
    def test_gh_path_and_host_are_fixed(self, run, _cli):
        run.return_value = CompletedProcess([], 0, b'{"items":[]}')
        self.assertEqual(github.search_projects("app&x=1 --hostname example.org"), [])
        args = run.call_args.args[0]
        self.assertEqual(
            args[:-1], ["gh", "api", "--hostname", "github.com", "--method", "GET"]
        )
        self.assertTrue(args[-1].startswith("search/repositories?q=app%26x%3D1"))

    @patch.dict(os.environ, GITHUB_TOKEN="")
    @patch.object(github, "_logged_in_cli", return_value=None)
    @patch.object(github, "urlopen")
    def test_anonymous_errors_are_safe(self, urlopen, _cli):
        urlopen.side_effect = HTTPError("url", 429, "private details", {}, None)
        with self.assertRaisesRegex(RuntimeError, "访问受限") as error:
            github.search_projects("workflow automation")
        self.assertNotIn("private details", str(error.exception))
        self.assertFalse(urlopen.call_args.args[0].has_header("Authorization"))
        urlopen.side_effect = TimeoutError()
        with self.assertRaisesRegex(RuntimeError, "网络"):
            github.refresh_project("example/collector")
