"""GitHub discovery and activity tests, with no credentials or network required."""

import base64
import io
import os
import unittest
from datetime import datetime, timezone
from subprocess import CompletedProcess
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from idea_collector import github, reposim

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
    def setUp(self):
        # Test GitHub's fallback order independently of any locally installed model.
        encoder = patch.object(reposim, "embed", side_effect=reposim.RepoSimUnavailable)
        encoder.start()
        self.addCleanup(encoder.stop)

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
    def test_bad_push_time_does_not_break_search_or_create_activity(self, get):
        for invalid in (123, "2026-02-30T00:00:00Z", "2026-1-2T00:00:00Z"):
            with self.subTest(invalid=invalid):
                bad = dict(REPO, full_name="example/other", pushed_at=invalid)
                get.side_effect = [{"items": [bad, REPO]}, [], []]
                projects = {
                    p["full_name"]: p for p in github.search_projects("automation", 2)
                }
                self.assertEqual(
                    projects[REPO["full_name"]]["activity_at"], REPO["pushed_at"]
                )
                other = projects[bad["full_name"]]
                self.assertEqual(other["pushed_at"], "")
                self.assertEqual(other["activity_at"], "")
                self.assertEqual(other["activity"], "暂无推送记录")
                self.assertEqual(other["events"], [])

    @patch.object(github, "_get")
    def test_bad_release_time_preserves_valid_commit(self, get):
        for invalid in ("2026-02-30T00:00:00Z", ["2026-01-02"]):
            with self.subTest(invalid=invalid):
                release = {"tag_name": "v1.2", "published_at": invalid}
                get.side_effect = [dict(REPO, pushed_at=None), COMMITS, release]
                project = github.refresh_project(REPO["full_name"])
                self.assertIsNone(project["release"])
                self.assertEqual(
                    project["activity_at"], COMMITS[0]["commit"]["committer"]["date"]
                )

    @patch.object(github, "_get")
    def test_valid_fractional_time_survives_a_malformed_commit(self, get):
        pushed = "2026-01-03T00:00:00.120Z"
        commit = dict(COMMITS[0]["commit"], committer={"date": "2026-1-2T03:04:05Z"})
        release = {"tag_name": "v1", "published_at": pushed}
        get.side_effect = [
            dict(REPO, pushed_at=pushed),
            [dict(COMMITS[0], commit=commit)],
            release,
        ]
        project = github.refresh_project(REPO["full_name"])
        self.assertEqual(project["activity_at"], pushed)
        self.assertEqual(project["activity_url"], project["url"])
        self.assertEqual(project["release"]["at"], "2026-01-03")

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

    @patch.dict(os.environ, GITHUB_TOKEN="")
    @patch.object(github, "_logged_in_cli", return_value=None)
    @patch.object(github, "_get")
    def test_project_network_separates_forks_and_readme_references(self, get, _cli):
        fork = dict(REPO, full_name="other/collector-fork", fork=True)
        guide = dict(REPO, full_name="Other/Collector-guide")
        readme = (
            "[example](https://github.com/example/collector/) "
            "https://github.com/example/lib.git https://github.com/EXAMPLE/lib/issues/4 "
            "https://github.com/sponsors/example https://github.com.evil/Bad/link"
        )

        def fetch(path):
            if path == "repos/example/collector":
                return dict(REPO, forks_count=4, open_issues_count=0, watchers_count=12,
                            subscribers_count=0, parent=dict(REPO, full_name="up/original"))
            if path.startswith("repos/example/collector/forks?"):
                return [fork, fork, dict(REPO, private=True, full_name="private/repo")]
            if path.endswith("/readme"):
                return dict(encoding="base64", content=base64.b64encode(readme.encode()).decode())
            if path.endswith("/dependency-graph/sbom"):
                raise RuntimeError("rate limited")
            self.assertTrue(path.startswith("search/repositories?"))
            query = parse_qs(urlsplit(path).query)["q"][0]
            self.assertIn("is:public", query)
            self.assertIn("in:readme", query)
            return {"items": [guide, guide, fork, REPO, dict(guide, visibility="internal")]}

        get.side_effect = fetch
        result = github.project_network(REPO["full_name"])
        self.assertEqual(get.call_count, 5)
        self.assertFalse(result["code_search"])
        self.assertEqual(result["nodes"][0]["forks"], 4)
        self.assertEqual(result["nodes"][0]["watchers"], 0)
        self.assertEqual(result["nodes"][0]["open_issues"], 0)
        self.assertEqual(result["errors"], [{"source":"dependencies","error":"rate limited"}])
        self.assertEqual(len(result["nodes"]), 5)
        self.assertCountEqual(
            [(e["source"], e["target"], e["kind"]) for e in result["edges"]],
            [
                ("up/original", "example/collector", "fork"),
                ("example/collector", "other/collector-fork", "fork"),
                ("other/collector-guide", "example/collector", "reference"),
                ("example/collector", "example/lib", "reference"),
            ],
        )

    @patch.dict(os.environ, GITHUB_TOKEN="placeholder")
    @patch.object(github, "_get")
    def test_project_samples_limit_each_direction_and_keep_multiple_evidence_types(self, get):
        repos = [dict(REPO, full_name=f"user{i}/tool") for i in range(18)]
        readme = "\n".join("https://github.com/" + r["full_name"] for r in repos)

        def fetch(path):
            if path == "repos/example/collector":
                return dict(REPO, forks_count=0)
            if path.endswith("/readme"):
                return dict(encoding="base64", content=base64.b64encode(readme.encode()).decode())
            if path.endswith("/dependency-graph/sbom"):
                return {}
            if path.startswith("search/code?"):
                hit = dict(repository=repos[0], path="example.py",
                           html_url="https://github.com/user0/tool/blob/abc/example.py")
                return {"items": [hit, hit]}
            self.assertTrue(path.startswith("search/repositories?"))
            return {"items": repos}

        get.side_effect = fetch
        result = github.project_network(REPO["full_name"])
        self.assertTrue(result["code_search"])
        self.assertEqual(result["nodes"][0]["readme_repos"], 18)
        self.assertEqual(len(result["nodes"]), result["limit"] + 1)
        inbound = [e for e in result["edges"] if e["target"] == REPO["full_name"]]
        self.assertEqual(len(inbound), result["limit"])
        self.assertEqual(inbound[0]["via"], "code")
        self.assertEqual(len(result["edges"]), result["limit"] * 2)
        self.assertEqual([e["source"] for e in result["errors"]], ["dependencies"])

    @patch.dict(os.environ, GITHUB_TOKEN="")
    @patch.object(github, "_logged_in_cli", return_value=None)
    @patch.object(github, "urlopen")
    def test_optional_github_resources_do_not_report_a_missing_project(self, urlopen, _cli):
        for suffix in ("", "/readme", "/dependency-graph/sbom"):
            urlopen.side_effect = HTTPError("url", 404, "Not Found", {}, None)
            message = "此数据源暂不可用" if suffix else "找不到此公开 GitHub 项目"
            with self.assertRaisesRegex(RuntimeError, message):
                github._get("repos/example/collector" + suffix)

    @patch.object(github, "_get")
    def test_project_network_validates_root_before_searching(self, get):
        with self.assertRaises(RuntimeError):
            github.project_network("example/../fake")
        get.assert_not_called()
        for bad in [dict(REPO, private=True), dict(REPO, full_name="other/name"), {}]:
            get.reset_mock()
            get.return_value = bad
            with self.assertRaises(RuntimeError):
                github.project_network(REPO["full_name"])
            get.assert_called_once_with("repos/example/collector")

    def test_incomplete_github_search_is_not_reported_as_no_matches(self):
        with patch.object(
            github,
            "_get",
            return_value={"incomplete_results": True, "items": []},
        ):
            with self.assertRaisesRegex(RuntimeError, "搜索结果不完整"):
                github.search_projects("workflow automation")
            with self.assertRaisesRegex(RuntimeError, "搜索结果不完整"):
                github._search_references("example/collector", False)

    def test_readme_attachment_urls_are_not_repositories(self):
        readme = (
            "https://github.com/user-attachments/assets/asset-id "
            "https://github.com/Example/Widget/releases "
            "https://github.com/example/tool/issues/3"
        )
        payload = {
            "encoding": "base64",
            "content": base64.b64encode(readme.encode()).decode(),
        }
        self.assertEqual(
            list(github._readme_links(payload)), ["Example/Widget", "example/tool"]
        )

    @patch.object(github, "_get")
    def test_reference_code_is_public_and_evidence_is_a_github_file(self, get):
        def hit(owner, **fields):
            repo = dict(full_name=f"{owner}/tool", private=False)
            return dict(repository={**repo, **fields}, path="docs/a.md",
                        html_url=f"https://github.com/{owner}/tool/blob/abc/docs/a.md")
        get.return_value = {"items": [
            hit("valid"), hit("internal", visibility="internal"), hit("private",private=True),
            dict(hit("bad"),html_url="https://not.github.com/"), hit("fork",fork=True),
            dict(hit("unknown"),repository={"full_name":"unknown/tool"}),
        ]}
        [(node, url, path)] = github._search_references("example/collector", True)
        self.assertIn("is%3Apublic", get.call_args.args[0])
        self.assertEqual(node["full_name"], "valid/tool")
        self.assertIsNone(node["stars"])
        self.assertIsNone(node["watchers"])
        self.assertEqual(url, "https://github.com/valid/tool/blob/abc/docs/a.md")
        self.assertEqual(path, "docs/a.md")

    def test_sbom_only_maps_direct_packages_with_github_evidence(self):
        def pkg(key, uri):
            return dict(SPDXID=key, name=key, externalRefs=[dict(
                referenceType="purl", referenceLocator=uri)])

        def rel(a, b, kind="DEPENDS_ON"):
            return dict(spdxElementId=a, relatedSpdxElement=b, relationshipType=kind)

        doc = dict(packages=[
            pkg("x", "pkg:golang/github.com/owner/tool/subdir@v2"),
            pkg("y", "pkg:githubactions/actions/checkout@v4"),
            pkg("z", "pkg:npm/unverified@1"),
            pkg("a", "pkg:github/other/lib@v1"),
        ], relationships=[
            rel("SPDXRef-DOCUMENT", "root", "DESCRIBES"), rel("root", "x"),
            rel("root", "y"), rel("root", "z"), rel("y", "a"),
        ])
        self.assertEqual(github._direct_dependencies({"sbom": doc}),
                         (3, [("owner/tool", "x"), ("actions/checkout", "y")]))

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
