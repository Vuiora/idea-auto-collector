"""Offline tests for the public Crossref literature adapter."""

from __future__ import annotations

import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from idea_collector import literature, reposim


def work(**changes):
    item = {
        "DOI": "10.1234/Example.DOI",
        "title": ["<b>Drone inspection</b> with multi-agent planning"],
        "author": [
            {"given": "Ada", "family": "Lovelace"},
            {"name": "Public Research Group"},
        ],
        "container-title": ["Journal of Field Robotics"],
        "abstract": "<jats:p>Inspect &amp; map infrastructure.</jats:p>",
        "type": "journal-article",
        "published": {"date-parts": [[2025, 6, 7]]},
        "deposited": {"date-parts": [[2026, 1, 2]]},
        "is-referenced-by-count": 12,
        "score": 8.5,
    }
    item.update(changes)
    return item


class LiteratureTests(unittest.TestCase):
    def setUp(self):
        # The source adapter's fallback order and fields must work without a model.
        encoder = patch.object(reposim, "embed", side_effect=reposim.RepoSimUnavailable)
        encoder.start()
        self.addCleanup(encoder.stop)
        pacing = patch.dict(literature._NEXT_REQUEST, search=0.0, lookup=0.0)
        pacing.start()
        self.addCleanup(pacing.stop)

    @patch.object(literature, "_get")
    @patch.object(reposim, "embed")
    def test_public_papers_are_scored_before_truncation(self, embed, get):
        get.return_value = {"message": {"items": [
            work(),
            work(DOI="10.1234/other", title=["Drone inspection at scale"], abstract=None),
            work(DOI="10.1234/excluded", title=["Other topic"], abstract=None),
        ]}}
        embed.return_value = [[1, 0], [0, 1], [1, 0]]
        (result,) = literature.search_papers("drone inspection language:python", limit=1)
        texts = embed.call_args.args[0]
        self.assertEqual(len(texts), 3)
        self.assertEqual(texts[0], "drone inspection")
        self.assertIn("Inspect & map infrastructure.", texts[1])
        self.assertEqual(texts[2], "Drone inspection at scale")
        self.assertEqual(result["doi"], "10.1234/other")
        self.assertEqual(result["similarity"]["basis"], "title")
        self.assertEqual(result["similarity"]["score"], 1.0)

    def test_normalize_doi_and_url_handle_common_forms_and_special_suffix(self):
        self.assertEqual(
            literature.normalize_doi(" DOI:10.1234/ABC.Def(A) "),
            "10.1234/abc.def(a)",
        )
        self.assertEqual(
            literature.normalize_doi("https://doi.org/10.1234/A(B)%3Fx=1"),
            "10.1234/a(b)?x=1",
        )
        self.assertEqual(
            literature.doi_url("10.1234/A(B)#C"),
            "https://doi.org/10.1234/a(b)%23c",
        )
        special = "10.1234/(old)<A>:1.2?%#"
        self.assertEqual(
            literature.normalize_doi(literature.doi_url(special)), special.lower()
        )
        for invalid in (
            "",
            None,
            "10.1234",
            "doi:10.12/x",
            "https://doi.org/10.1234/x?redirect=https://example.com",
            "10.1234/a b",
            "10.1234/../works",
            "https:///10.1234/test",
            "https://doi.org/10.1234/abc%zz",
            "https://doi.org/10.1234/%2E%2E",
            "https://doi.org/10.1234/%00",
            "https://doi.org@not.local/10.1234/x",
            "https://example.com/10.1234/x",
            "https://[bad-host]/10.1234/x",
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    literature.normalize_doi(invalid)

    @patch.object(literature, "urlopen")
    def test_search_strips_github_qualifiers_and_repository_owner(self, urlopen):
        payload = {"message": {"items": [work()]}}
        urlopen.return_value = io.BytesIO(json.dumps(payload).encode())
        papers = literature.search_papers(
            "owner/multi-agent-inspection language:python stars:>50 org:private",
            1,
        )
        self.assertEqual(len(papers), 1)
        query = parse_qs(urlsplit(urlopen.call_args.args[0].full_url).query)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.host, "api.crossref.org")
        self.assertFalse(request.has_header("Authorization"))
        self.assertNotIn("mailto", query)
        self.assertNotIn("private", request.full_url)
        self.assertIn("type:journal-article", query["filter"][0])
        self.assertEqual(query["query.bibliographic"], ["multi agent inspection"])
        self.assertNotIn("owner", query["query.bibliographic"][0])
        self.assertEqual(
            set(papers[0]),
            {
                "doi",
                "title",
                "authors",
                "venue",
                "abstract",
                "type",
                "published",
                "deposited",
                "citations",
                "url",
            },
        )
        self.assertEqual(papers[0]["doi"], "10.1234/example.doi")
        self.assertEqual(papers[0]["authors"], "Ada Lovelace, Public Research Group")
        self.assertEqual(papers[0]["abstract"], "Inspect & map infrastructure.")

    @patch.object(literature, "urlopen")
    def test_search_keeps_structured_reference_dois_only(self, urlopen):
        payload = {
            "message": {
                "items": [
                    work(
                        reference=[
                            {"DOI": "10.1234/Referenced.Work"},
                            {"DOI": "not-a-doi"},
                            {"DOI": "10.1234/EXAMPLE.DOI"},
                            {"first-page": "12"},
                        ],
                        **{"reference-count": 4},
                    ),
                    work(
                        DOI="10.1234/empty-references",
                        title=["Drone inspection with no references"],
                        reference=[],
                        **{"references-count": 0},
                    ),
                ]
            }
        }
        urlopen.return_value = io.BytesIO(json.dumps(payload).encode())

        result = literature.search_papers("drone inspection", 2)

        fields = parse_qs(urlsplit(urlopen.call_args.args[0].full_url).query)["select"][0].split(",")
        self.assertIn("reference", fields)
        self.assertIn("references-count", fields)
        self.assertNotIn("reference-count", fields)
        self.assertEqual(result[0]["reference_dois"], ["10.1234/referenced.work"])
        self.assertEqual(result[1]["reference_dois"], [])

    @patch.object(literature, "urlopen")
    def test_private_github_qualifiers_are_rejected_before_network(self, urlopen):
        for qualifier in (
            "is:private",
            "is:internal",
            "visibility:private",
            "visibility:internal",
            "-is:public",
            "-visibility:public",
            'VISIBILITY: "Internal"',
            "IS : PRIVATE",
        ):
            with self.subTest(qualifier=qualifier):
                with self.assertRaisesRegex(RuntimeError, "公开") as error:
                    literature.search_papers("sensitive-keyword，" + qualifier)
                self.assertNotIn("sensitive-keyword", str(error.exception))
        urlopen.assert_not_called()

    @patch.object(literature, "urlopen")
    def test_search_deduplicates_filters_future_and_unrelated_records(self, urlopen):
        payload = {
            "message": {
                "items": [
                    work(),
                    work(DOI="10.1234/EXAMPLE.DOI"),
                    work(DOI="10.1234/sametitle"),
                    work(
                        DOI="10.1234/future",
                        title=["Drone inspection"],
                        published={"date-parts": [[9999]]},
                    ),
                    work(
                        DOI="10.1234/other",
                        title=["Unrelated marine biology"],
                        abstract="Coral reefs",
                    ),
                    work(DOI="not-a-doi", title=["Drone inspection"]),
                    work(DOI="10.1234/non-academic", type="journal-issue"),
                    work(DOI="10.1234/missing", title={"data": 1}),
                    work(DOI="10.1234/malformed", published={"date-parts": [[10**20]]}),
                    work(
                        DOI="10.1234/unrelated",
                        title=["Drone racing"],
                        **{"container-title": ["Inspection and robotics"]},
                    ),
                    None,
                ]
            }
        }
        urlopen.return_value = io.BytesIO(json.dumps(payload).encode())
        result = literature.search_papers("drone inspection", limit=3)
        self.assertEqual([row["doi"] for row in result], ["10.1234/example.doi"])
        urlopen.assert_called_once()

    @patch.object(literature, "urlopen")
    def test_refresh_uses_encoded_doi_and_converts_dates(self, urlopen):
        item = work(
            DOI="10.1234/a/b?special",
            title=["A title"],
            published={"date-parts": [[2024, 11]]},
            deposited={"date-parts": [[9999, 1, 1]]},
            **{"is-referenced-by-count": -3},
        )
        urlopen.return_value = io.BytesIO(json.dumps({"message": item}).encode("utf-8"))
        result = literature.refresh_paper("10.1234/A/B?special")
        request = urlopen.call_args.args[0]
        self.assertIn("10.1234%2Fa%2Fb%3Fspecial", request.full_url)
        self.assertEqual(result["published"], "2024-11")
        self.assertIsNone(result["deposited"])
        self.assertIsNone(result["citations"])

    @patch.object(literature, "urlopen")
    def test_missing_publication_date_is_rejected_without_leaking_response(
        self, urlopen
    ):
        urlopen.return_value = io.BytesIO(
            json.dumps({"message": work(published=None, issued=None)}).encode()
        )
        with self.assertRaisesRegex(RuntimeError, "元数据不完整"):
            literature.refresh_paper("10.1234/example")

    @patch.object(literature, "urlopen")
    def test_network_errors_are_short_and_do_not_include_server_body(self, urlopen):
        urlopen.side_effect = HTTPError(
            "https://api.crossref.org/works",
            429,
            "private server detail",
            {},
            io.BytesIO(b"secret response"),
        )
        with self.assertRaisesRegex(literature.CrossrefUnavailable, "限流") as error:
            literature.search_papers("drone inspection")
        self.assertNotIn("private server detail", str(error.exception))

    @patch.object(literature.time, "sleep")
    @patch.object(literature, "urlopen")
    def test_crossref_unavailable_is_for_service_wide_errors(self, urlopen, sleep):
        for code in (403, 429, 500, 502, 503, 599, 404, 400):
            urlopen.side_effect = HTTPError("url", code, "private detail", {}, None)
            with self.subTest(code=code), self.assertRaises(RuntimeError) as error:
                literature.refresh_paper("10.1234/test")
            self.assertEqual(
                isinstance(error.exception, literature.CrossrefUnavailable),
                code not in (400, 404),
            )
            self.assertNotIn("private detail", str(error.exception))
            if code in (403, 429, 503):
                self.assertIn("限流", str(error.exception))
            elif code >= 500:
                self.assertIn(f"HTTP {code}", str(error.exception))
        urlopen.side_effect = TimeoutError("private detail")
        with self.assertRaisesRegex(literature.CrossrefUnavailable, "网络"):
            literature.search_papers("public terms")

    @patch.object(literature, "urlopen")
    def test_only_filters_return_empty_without_network(self, urlopen):
        for query in (
            "language:python stars:>50 org:example",
            'language:"Jupyter Notebook" no:label user:example',
            "in:name,description,readme created:2025-10-01",
            "repo:private/repo-name -org:secret",
            "",
        ):
            self.assertEqual(literature.search_papers(query), [])
        urlopen.assert_not_called()

    @patch.object(literature, "_get")
    def test_chinese_keywords_and_partial_publication_dates(self, get):
        get.return_value = {
            "message": {
                "items": [
                    work(
                        title=["项目管理的实践"],
                        published=None,
                        issued={"date-parts": [[2024]]},
                        deposited={"date-parts": [[2025, 4]]},
                        abstract="<jats:p>无标记</jats:p><p>新段落</p><script>private</script>"
                        + "x" * 3000,
                        author=12,
                        **{"is-referenced-by-count": True},
                    )
                ]
            }
        }
        (paper,) = literature.search_papers("项目管理，language:python")
        self.assertEqual(
            parse_qs(get.call_args.args[0])["query.bibliographic"], ["项目管理"]
        )
        self.assertEqual(paper["published"], "2024")
        self.assertIsNone(paper["deposited"])
        self.assertIsNone(paper["citations"])
        self.assertEqual(paper["authors"], "")
        self.assertEqual(len(paper["abstract"]), 2000)
        self.assertTrue(paper["abstract"].startswith("无标记 新段落"))
        self.assertNotIn("private", paper["abstract"])

    @patch.object(literature, "_get")
    def test_encoded_doi_matches_across_search_and_refresh(self, get):
        encoded = "10.1234%2FExample%2FPart%23A%252F"
        canonical = "10.1234/example/part#a%2f"
        get.return_value = {"message": {"items": [
            work(DOI="10.1234%2Fbroken%zz"),
            work(DOI=encoded),
            work(DOI=canonical, title=["Drone inspection duplicate"]),
        ]}}
        (paper,) = literature.search_papers("drone inspection")
        self.assertEqual(paper["doi"], canonical)
        self.assertEqual(paper["title"], "Drone inspection with multi-agent planning")
        self.assertEqual(paper["url"], "https://doi.org/10.1234/example/part%23a%252f")
        get.return_value = {"message": work(DOI=paper["url"])}
        self.assertEqual(literature.refresh_paper("doi:" + encoded), paper)
        get.assert_called_with("", doi=canonical)
        for invalid in ("10.1234%2F%FF", "10.1234%2f..%2fx", "10.1234%2Fa%00"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                literature.normalize_doi(invalid)

    @patch.object(literature, "_get")
    def test_bad_publication_dates_do_not_hide_valid_results(self, get):
        for parts in ([2025, 2, 29], [2024, True], [2024, 2, 10**20]):
            with self.subTest(parts=parts):
                invalid = work(published={"date-parts": [parts]})
                valid = work(published={"date-parts": [[2024, 2, 29]]})
                get.return_value = {"message": {"items": [invalid, valid]}}
                (paper,) = literature.search_papers("drone inspection")
                self.assertEqual(paper["published"], "2024-02-29")
                get.return_value = {"message": invalid}
                with self.assertRaisesRegex(RuntimeError, "日期无效"):
                    literature.refresh_paper(paper["doi"])

    @patch.object(literature, "_get")
    def test_refresh_refuses_an_unrelated_doi(self, get):
        get.return_value = {"message": work()}
        with self.assertRaisesRegex(RuntimeError, "不匹配"):
            literature.refresh_paper("10.1234/other")

    @patch.object(literature, "_get")
    def test_published_date_uses_most_precise_compatible_field(self, get):
        record = work(
            published={"date-parts": [[2025]]},
            **{
                "published-online": {"date-parts": [[2025, 6]]},
                "published-print": {"date-parts": [[2025, 6, 7]]},
            },
        )
        get.return_value = {"message": record}
        for parts, expected in (
            ([2025, 6, 7], "2025-06-07"),
            ([2025, 7, 8], "2025-06"),
            ([2024, 1, 1], "2025-06"),
            ([2025, 6, 31], "2025-06"),
        ):
            record["published-print"] = {"date-parts": [parts]}
            with self.subTest(parts=parts):
                paper = literature.refresh_paper("10.1234/example.doi")
                self.assertEqual(paper["published"], expected)

    @patch.object(literature, "_get")
    def test_jats_and_deposit_timestamp(self, get):
        get.return_value = {
            "message": work(
                abstract="&lt;jats:p&gt;Summary &amp; data&lt;/jats:p&gt;",
                deposited={"date-time": "2025-09-12T15:01:40Z"},
            )
        }
        record = literature.refresh_paper("10.1234/example.doi")
        self.assertEqual(record["abstract"], "Summary & data")
        self.assertEqual(record["deposited"], "2025-09-12")

    @patch.object(literature, "_get")
    def test_relevance_and_recency(self, get):
        get.return_value = {
            "message": {
                "items": [
                    work(
                        title=["Drone inspection first attempt"],
                        published={"date-parts": [[1990]]},
                    ),
                    work(DOI="10.1234/new", title=["Drone inspection in practice"]),
                ]
            }
        }
        self.assertEqual(
            literature.search_papers("drone inspection", 1)[0]["doi"], "10.1234/new"
        )

    @patch.object(literature.time, "sleep")
    @patch.object(literature.time, "monotonic", return_value=1.0)
    @patch.object(literature, "urlopen")
    def test_crossref_rate_limits_and_single_active_connection(
        self, urlopen, clock, sleep
    ):
        def request(req, **kwargs):
            self.assertTrue(literature._LOCK.locked())
            value = {"items": []} if "?" in req.full_url else work()
            return io.BytesIO(json.dumps({"message": value}).encode())

        urlopen.side_effect = request
        for _ in range(2):
            literature.search_papers("public query")
            literature.refresh_paper("10.1234/example.doi")
        self.assertEqual(sleep.call_count, 2)
        self.assertGreaterEqual(sleep.call_args_list[0].args[0], 1.0)
        self.assertGreaterEqual(sleep.call_args_list[1].args[0], 0.2)

    @patch.object(literature.time, "sleep")
    @patch.object(literature, "urlopen")
    def test_malformed_data_and_timeout_do_not_disclose_details(self, urlopen, sleep):
        for response in (
            TimeoutError("private server detail"),
            io.BytesIO(b"private server detail"),
            io.BytesIO(b'{"message":{"items":"private server detail"}}'),
        ):
            urlopen.side_effect = [response]
            with self.assertRaises(RuntimeError) as err:
                literature.search_papers("public terms")
            self.assertNotIn("private", str(err.exception))


if __name__ == "__main__":
    unittest.main()
