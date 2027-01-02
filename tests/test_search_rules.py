"""Search the two public sources with fixtures and check the local ranking input."""

import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from idea_collector import association, github, literature, reposim, search_rules

QUERY = '"time series" +forecasting energy|weather -tutorial ?probabilistic language:Python'
TARGET = "time series forecasting energy weather"


def project(name, description):
    return dict(full_name="org/" + name, visibility="public", description=description)


def work(name, title, abstract=""):
    return dict(
        DOI="10.1234/" + name, title=[title], abstract=abstract,
        published={"date-parts": [[2024]]}, type="journal-article",
    )


class SearchRuleTests(unittest.TestCase):
    def test_bounded_alternatives_exact_phrases_and_word_boundaries(self):
        rules = search_rules.parse('“time series” +C++ source OR model abc|xyz -"case study"')
        self.assertEqual(len(list(rules.variants())), 4)
        match = rules.matcher(papers=True)
        title = "Time-Series forecasting in C++"
        self.assertTrue(match.accepts(dict(title=title, abstract="model abc")))
        for abstract in ("models abc", "source", "model xyz case study", "model abcd"):
            self.assertFalse(match.accepts(dict(title=title, abstract=abstract)))
        self.assertFalse(match.accepts(dict(title="Time", abstract="series C++ source abc")))
        self.assertFalse(match.accepts(dict(title="Time Series in C", abstract="source abc")))
        self.assertFalse(match.accepts(dict(title="Time affects series in C++", abstract="source abc")))
        for query in ("a|b c|d e|f", "-none", "?maybe", "a||b", '""', '"unfinished',
                      "a|language:Python", "hello +", "word -WORD"):
            with self.subTest(query=query), self.assertRaises(ValueError):
                search_rules.parse(query)

    @patch.object(reposim, "embed")
    @patch.object(github, "_get")
    def test_repository_alternatives_merge_and_filter_before_reranking(self, get, embed):
        first = project("time-series", "Energy forecasting")
        preferred = project("probabilistic", "Weather forecasting with time series")
        get.side_effect = [
            {"items": [first, project("other", "Energy forecasting"),
                       project("tutorial", "Energy forecasting with time series")]},
            {"items": [preferred, first, project("time-series-forecasting", "solar")]},
            [],
        ]
        embed.return_value = [[1, 0], [1, 0], [0, 1]]
        (result,) = github.search_projects(QUERY, limit=1)
        self.assertEqual(result["full_name"], "org/probabilistic")
        self.assertEqual(result["similarity"]["score"], 0)
        self.assertEqual(get.call_count, 3)
        for call, choice in zip(get.call_args_list, ["energy", "weather"]):
            params = parse_qs(urlsplit(call.args[0]).query)
            self.assertEqual(params["q"], [
                f'"time series" forecasting {choice} language:Python is:public archived:false'
            ])
        self.assertEqual(get.call_args.args[0], "repos/org/probabilistic/commits?per_page=30")
        live_input = embed.call_args.args[0]
        self.assertEqual(live_input, [TARGET, "org/time-series\nEnergy forecasting",
                                     "org/probabilistic\nWeather forecasting with time series"])
        association.score_saved(QUERY, [first, project("excluded", "tutorial"), preferred], papers=False)
        self.assertEqual(embed.call_args.args[0], live_input)

    @patch.object(reposim, "embed", side_effect=reposim.RepoSimUnavailable)
    @patch.object(literature, "_get")
    def test_papers_get_one_positive_query_and_apply_the_same_rules_offline(self, get, embed):
        get.return_value = {"message": {"items": [
            work("first", "Time series forecasting for energy"),
            work("b", "Weather forecasting", "Probabilistic time series"),
            work("c", "Time series forecasting", "Energy tutorial"),
            work("d", "Time series forecasting"),
            work("e", "Weather and energy time series"),
        ]}}
        results = literature.search_papers(QUERY)
        self.assertEqual([p["doi"] for p in results], ["10.1234/b", "10.1234/first"])
        get.assert_called_once()
        self.assertEqual(parse_qs(get.call_args.args[0])["query.bibliographic"], [TARGET])
        self.assertEqual(embed.call_args.args[0][0], TARGET)
        self.assertEqual(len(embed.call_args.args[0]), 3)
        embed.side_effect = None
        embed.return_value = [[1], [1], [1]]
        scored = association.score_saved(QUERY, [*results, {"title": "tutorial"}], papers=True)
        self.assertEqual([p["doi"] for p in results], [p["doi"] for p in scored])
        self.assertEqual(embed.call_args.args[0][0], TARGET)

    @patch.object(github, "_get")
    @patch.object(literature, "_get")
    def test_sensitive_input_never_reaches_a_public_source(self, papers, projects):
        for secret in ("IS : PRIVATE", '-visibility:"public"', 'visibility:"internal"',
                       "token=fake_value", r"C:\Users\example", "user@example.com",
                       "sk-abcdefghijklmnop", "https://example.org/data",
                       "API_KEY＝BuriedSubject", "is：private"):
            for search in (github.search_projects, literature.search_papers):
                with self.subTest(secret=secret, source=search.__name__):
                    with self.assertRaises((ValueError, RuntimeError)) as error:
                        search("topic " + secret)
                    self.assertNotIn(secret, str(error.exception))
        papers.assert_not_called()
        projects.assert_not_called()

    def test_qualifiers_do_not_absorb_adjacent_rules_or_disclose_organization_names(self):
        query = 'topic org: ExampleOrg language:"Jupyter Notebook",-demo,?prefer in:name,description'
        variants, target, _ = github._search_plan(query)
        self.assertEqual(variants, ['topic org:ExampleOrg language:"Jupyter Notebook" in:name,description'])
        self.assertEqual(target, "topic")
        self.assertEqual(literature._search_plan(query)[0], "topic")

    def test_listed_exclusions_and_preferences_never_become_public_search_terms(self):
        query = 'workflow -demo, tutorial、"case study" ?docs，examples;tests,language:Python automation'
        rules = search_rules.parse(query)
        self.assertEqual(rules.excluded, ["demo", "tutorial", '"case study"'])
        self.assertEqual(rules.preferred, ["docs", "examples", "tests"])
        variants, target, repos = github._search_plan(query)
        terms, _, papers = literature._search_plan(query)
        self.assertEqual(variants, ["workflow automation language:Python"])
        self.assertEqual(target, "workflow automation")
        self.assertEqual(terms, target)
        self.assertFalse(repos.accepts(project("workflow", "a tutorial")))
        self.assertFalse(papers.accepts({"title": "Workflow case study"}))
        works = [{"title": "Workflow"}, {"title": "Workflow examples"}]
        self.assertEqual(papers.prioritize(works), works[::-1])
        self.assertEqual(search_rules.parse("workflow -a,b,?c,d,+e").positive, ["workflow", "e"])
        with self.assertRaises(ValueError):
            search_rules.parse("workflow -a,b|c")

    def test_cli_flags_do_not_end_a_local_list_or_expose_following_terms(self):
        query = "workflow -demo,--preview,nightly ?docs, --json,examples automation language:Python"
        variants, target, repos = github._search_plan(query)
        terms, _, papers = literature._search_plan(query)
        self.assertEqual(variants, ["workflow automation language:Python"])
        self.assertEqual(target, "workflow automation")
        self.assertEqual(terms, target)
        self.assertFalse(repos.accepts(project("workflow", "Supports --preview")))
        self.assertFalse(papers.accepts({"title": "Nightly workflow automation"}))
        works = [{"title": "Workflow"}, {"title": "Workflow examples"},
                 {"title": "Workflow examples with --json"}]
        self.assertEqual(papers.prioritize(works), works[::-1])
        self.assertEqual(search_rules.parse("workflow --preview").positive, ["workflow", "--preview"])

    def test_translated_queries_keep_unmapped_terms_and_preserve_quoted_text(self):
        self.assertEqual(github._keywords("珊瑚礁协作自动化"), "珊瑚礁 collaboration automation")
        self.assertEqual(github._keywords('"项目管理" in:name,description'), '"项目管理" in:name,description')
        variants, target, matcher = github._search_plan("+工作流 ?部署 -测试")
        self.assertEqual(variants, ["workflow"])
        self.assertEqual(target, "workflow")
        self.assertTrue(matcher.accepts(project("workflow", "deployment")))
        self.assertFalse(matcher.accepts(project("workflow", "testing")))
        self.assertFalse(matcher.accepts(project("tools", "workflows")))
        matches = search_rules.parse("项目 +数据 -广告").matcher(papers=True)
        self.assertTrue(matches.accepts({"title": "项目数据分析"}))
        self.assertFalse(matches.accepts({"title": "项目数据分析", "abstract": "包括广告"}))
