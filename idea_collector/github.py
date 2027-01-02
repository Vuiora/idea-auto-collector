"""Public GitHub project discovery and evidence for the idea tracker."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlencode
from urllib.request import Request, urlopen

from . import search_rules

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_REPOSITORY = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+")
_KEYWORDS = {
    "产品设计": "product design",
    "产品": "product",
    "技术研究": "software",
    "研发": "development",
    "开发": "development",
    "市场研究": "market research",
    "竞品分析": "competitive analysis",
    "用户体验": "user experience",
    "用户反馈": "user feedback",
    "用户研究": "user research",
    "运营增长": "growth",
    "营销": "marketing",
    "工作流": "workflow",
    "流程": "workflow",
    "自动化": "automation",
    "开源": "open source",
    "项目管理": "project management",
    "任务管理": "task management",
    "数据分析": "data analytics",
    "数据": "data",
    "团队协作": "team collaboration",
    "协作": "collaboration",
    "知识库": "knowledge base",
    "文档": "documentation",
    "搜索": "search",
    "检索": "search",
    "测试": "testing",
    "部署": "deployment",
    "发布": "release",
    "安全": "security",
    "权限": "permissions",
}
# Match whole phrases first so a compound contributes its terms only once.
_PHRASES = re.compile("|".join(sorted(_KEYWORDS, key=len, reverse=True)))
_NETWORK_LIMIT = 12
_SNAPSHOT_FILE_BYTES = 128 * 1024


def _translate(term):
    if term.startswith('"') or not _PHRASES.search(term):
        return term
    # Keep unknown subject names beside mapped phrases. Drop question framing.
    text = _PHRASES.sub(lambda m: f" {_KEYWORDS[m[0]]} ", term)
    text = re.sub(r"如何|减少|时的|重复工作|[。!?:、()]", " ", text)
    return " ".join(text.split())


def _join(terms, filters):
    # Preserve quoted phrases and whole qualifiers, including multi-value "in:".
    unique = {}
    for term in terms:
        for word in [term] if term.startswith('"') else _translate(term).split():
            unique.setdefault(word.casefold(), word)
    return " ".join([*unique.values(), *filters])


def _search_plan(query):
    if not isinstance(query, str) or not query.strip():
        raise RuntimeError("请填写项目检索关键词")
    try:
        rules = search_rules.parse(query)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from None
    variants = list(dict.fromkeys(_join(terms, rules.filters) for terms in rules.variants()))
    if any(not terms or len(terms) > 220 for terms in variants):
        raise RuntimeError("请填写 1 到 220 个字符的项目检索关键词")
    target = " ".join(
        _translate(term).strip('"') for group in rules.groups for term in group
    ) or variants[0]
    return variants, target, rules.matcher(translate=_translate)


def _keywords(query):
    return _search_plan(query)[0][0]


@lru_cache(maxsize=1)
def _logged_in_cli():
    """Let gh manage its credentials, without reading or exporting a token."""
    cli = shutil.which("gh")
    if cli:
        try:
            status = subprocess.run(
                [cli, "auth", "status", "--active", "--hostname", "github.com"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=_NO_WINDOW,
                timeout=8,
            )
            if status.returncode == 0:
                return cli
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def _http_error(code, path):
    if code in (403, 429):
        return RuntimeError("GitHub 访问受限，请稍后重试或配置 GITHUB_TOKEN")
    if code == 401:
        return RuntimeError("GitHub 凭据无效，请检查 GITHUB_TOKEN 或 gh 登录状态")
    if code == 404:
        # A missing README or SBOM does not mean the repository is missing.
        if path.startswith("repos/") and _REPOSITORY.fullmatch(path[6:]):
            return RuntimeError("找不到此公开 GitHub 项目")
        return RuntimeError("此数据源暂不可用")
    if code == 422:
        return RuntimeError("GitHub 无法解析检索条件，请精简关键词")
    return RuntimeError(f"GitHub 请求失败（HTTP {code}）")


def _get(path):
    token = os.getenv("GITHUB_TOKEN", "").strip()
    cli = None if token else _logged_in_cli()
    try:
        if cli:
            # Only internal paths built from validated names or urlencode reach gh.
            result = subprocess.run(
                [cli, "api", "--hostname", "github.com", "--method", "GET", path],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=_NO_WINDOW,
                timeout=10,
            )
            if result.returncode:
                error = json.loads(result.stdout or b"{}")
                if isinstance(error, dict) and str(error.get("status")).isdigit():
                    raise _http_error(int(error["status"]), path)
                raise RuntimeError("GitHub CLI 请求失败，请检查网络和 gh 登录状态")
            return json.loads(result.stdout)
        request = Request(
            "https://api.github.com/" + path,
            headers={
                "User-Agent": "Idea-Auto-Collector",
                "Accept": "application/vnd.github+json",
            },
        )
        if token:
            # Never forward this credential on a redirect.
            request.add_unredirected_header("Authorization", f"Bearer {token}")
        with urlopen(request, timeout=8) as response:
            return json.load(response)
    except HTTPError as exc:
        exc.close()
        raise _http_error(exc.code, path) from None
    except (OSError, HTTPException, subprocess.TimeoutExpired):
        raise RuntimeError("无法连接 GitHub，请检查网络后重试") from None
    except ValueError:
        raise RuntimeError("无法读取 GitHub 数据，请检查服务或凭据") from None


def _validate_name(name):
    if (
        not isinstance(name, str)
        or not _REPOSITORY.fullmatch(name)
        or name.split("/")[1] in (".", "..")
    ):
        raise RuntimeError("GitHub 项目名应为 owner/repo")


def _timestamp(value):
    """Validate GitHub UTC timestamps before the timeline slices their date."""
    if not isinstance(value, str) or value[10:11] != "T":
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo and stamp.date().isoformat() == value[:10] else None


def _add_commits(project, commits):
    """Keep the branch tip and sample up to five well-spaced historical dates."""
    by_day = {}
    for index, item in enumerate(commits):
        try:
            commit = item["commit"]
            title = commit["message"].strip().splitlines()[0][:180]
            when = commit["committer"]["date"]
            stamp = _timestamp(when)
            sha = item["sha"]
            if stamp is None or not re.fullmatch("[0-9a-f]{40}", sha):
                continue
        except (KeyError, IndexError, TypeError, AttributeError, ValueError):
            continue
        link = f"{project['url']}/commit/{sha}"
        if index == 0:
            project.update(activity=title, activity_url=link, activity_at=when)
        day = stamp.date()
        by_day.setdefault(day, {"at": day.isoformat(), "text": title, "url": link})
    if not by_day or "events" not in project:
        return
    # The first date anchors the timeline. Pick the date farthest from all
    # selected dates at each step, so a burst of commits cannot crowd it out.
    first = next(iter(by_day))
    selected = [first]
    pending = [day for day in by_day if day < first]
    while pending and len(selected) < 6:
        day = max(pending, key=lambda d: min(abs(d - other) for other in selected))
        pending.remove(day)
        selected.append(day)
    project["events"] = [by_day[d] for d in sorted(selected[1:], reverse=True)]


def _project(item, *, history=True):
    if not isinstance(item, dict) or not item.get("full_name"):
        raise RuntimeError("GitHub 项目数据不完整")
    if item.get("private") or item.get("visibility") != "public":
        raise RuntimeError("只支持公开 GitHub 项目")
    name = item["full_name"]
    _validate_name(name)
    url = "https://github.com/" + name
    pushed = item.get("pushed_at")
    if _timestamp(pushed) is None:
        pushed = ""
    project = dict(
        full_name=name,
        url=url,
        description=item.get("description") or "",
        stars=item.get("stargazers_count") or 0,
        pushed_at=pushed,
        archived=bool(item.get("archived")),
        language=item.get("language") or "",
        activity=f"最近推送于 {pushed[:10]}" if pushed else "暂无推送记录",
        activity_url=url,
        activity_at=pushed,
    )
    if history:
        project["events"] = []
        if isinstance(item.get("similarity"), dict):
            project["similarity"] = item["similarity"]
    # pushed_at covers all branches. Only label an actual default-branch
    # commit as a commit, using its own timestamp and immutable permalink.
    try:
        commits = _get(f"repos/{name}/commits?per_page={30 if history else 1}")
        if isinstance(commits, list):
            _add_commits(project, commits)
    except RuntimeError:
        # An empty repository or exhausted core quota still has useful
        # metadata in the search API, which has a separate rate limit.
        pass
    return project


def search_projects(query: str, limit: int = 5) -> list[dict]:
    """Rank public candidates locally before fetching the selected commit histories."""
    from .association import rerank

    if not isinstance(limit, int) or not 1 <= limit <= 10:
        raise RuntimeError("每次检索可返回 1 到 10 个项目")
    variants, target, matcher = _search_plan(query)
    # Use one bounded search per alternative so other terms and filters apply
    # to every branch. Merge by source rank before limiting or loading commits.
    found = {}
    for terms in variants:
        params = urlencode(
            {"q": terms + " is:public archived:false", "per_page": limit * 3}
        )
        result = _get("search/repositories?" + params)
        if (
            not isinstance(result, dict)
            or result.get("incomplete_results") is True
            or not isinstance(result.get("items"), list)
        ):
            raise RuntimeError("GitHub 搜索结果不完整")
        for position, item in enumerate(result["items"]):
            if (
                isinstance(item, dict)
                and not item.get("private")
                and not item.get("archived")
                and item.get("visibility") == "public"
                and _repo_name(item.get("full_name"))
                and matcher.accepts(item)
            ):
                name = item["full_name"].casefold()
                if name not in found or position < found[name][0]:
                    found[name] = (position, item)
    if not found:
        return []
    now = datetime.now(timezone.utc)

    def score(entry):
        position, item = entry
        pushed = _timestamp(item.get("pushed_at"))
        age = (now - pushed).days if pushed else 9999
        # Keep relevance primary while demoting stale high-ranking projects.
        return position + (0 if age <= 90 else 3 if age <= 365 else 9)

    # Keep GitHub relevance and recency as the fallback and tie-breaker.
    candidates = [item for _, item in sorted(found.values(), key=score)]
    candidates = matcher.prioritize(rerank(target, candidates))
    with ThreadPoolExecutor(max_workers=3) as executor:
        return list(executor.map(_project, candidates[:limit]))


class _PartialSnapshot(Exception):
    """Pass usable files through lru_cache without caching an incomplete sample."""

    def __init__(self, files):
        super().__init__("GitHub 文件样本不完整")
        self.files = files


def public_snapshot(name: str, sha: str) -> dict[str, str]:
    """Read a bounded, commit-pinned sample, rechecking visibility even on cache hits."""
    _validate_name(name)
    if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{40}", sha):
        raise RuntimeError("GitHub 提交标识无效")
    repo = _network_node(_get(f"repos/{name}"))
    if not repo or repo["id"] != name.lower():
        raise RuntimeError("只支持公开 GitHub 项目")
    try:
        return _snapshot_files(name, sha).copy()
    except _PartialSnapshot as partial:
        return partial.files


@lru_cache(maxsize=16)
def _snapshot_files(name, sha):
    listing = _get(f"repos/{name}/git/trees/{sha}?recursive=1")
    if not isinstance(listing, dict) or not isinstance(listing.get("tree"), list):
        raise RuntimeError("GitHub 文件列表无效")
    readmes, requirements, sources = [], [], []
    for entry in listing["tree"]:
        if not isinstance(entry, dict) or entry.get("type") != "blob":
            continue
        path, size = entry.get("path"), entry.get("size")
        if (
            entry.get("mode") not in ("100644", "100755")
            or not isinstance(path, str) or len(path) > 512 or "\\" in path
            or any(not part or part.startswith(".") for part in path.split("/"))
            or type(size) is not int or not 0 < size <= _SNAPSHOT_FILE_BYTES
        ):
            continue
        parts = path.lower().split("/")
        if parts[-1] in ("readme.md", "readme.rst"):
            readmes.append(entry)
        elif parts[-1] == "requirements.txt":
            requirements.append(entry)
        elif parts[-1].endswith(".py") and not {"venv", "vendor", "node_modules"} & set(parts):
            sources.append(entry)

    def priority(entry):
        path = entry["path"].lower()
        parts = path.split("/")
        secondary = parts[-1] in ("__init__.py", "setup.py") or any(
            folder in ("docs", "examples", "tests", "test") for folder in parts[:-1]
        )
        return secondary, len(parts), path

    # Reserve both text views even when there are thousands of Python files.
    sample = (
        sorted(readmes, key=priority)[:1]
        + sorted(requirements, key=priority)[:1]
        + sorted(sources, key=priority)[:6]
    )

    failed = object()

    def fetch(entry):
        # Never pass API credentials, use a URL from the tree, or write a file to disk.
        path = entry["path"]
        request = Request(
            f"https://raw.githubusercontent.com/{name}/{sha}/" + quote(path),
            headers={"User-Agent": "Idea-Auto-Collector"},
        )
        try:
            with urlopen(request, timeout=5) as response:
                data = response.read(entry["size"] + 1)
            if len(data) < entry["size"]:
                return failed
            if len(data) > entry["size"] or b"\x00" in data:
                return None
            blob = f"blob {len(data)}\0".encode() + data
            if hashlib.sha1(blob, usedforsecurity=False).hexdigest() != entry.get("sha"):
                return None
            return path, data.decode("utf-8-sig")
        except HTTPError as exc:
            exc.close()
        except UnicodeError:
            return None
        except (HTTPException, OSError):
            pass
        return failed

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(fetch, sample))
    files = dict(result for result in results if result is not None and result is not failed)
    if sample and not files:
        raise RuntimeError("无法读取公开提交的文件")
    if listing.get("truncated") or failed in results:
        raise _PartialSnapshot(files)
    return files


def refresh_project(full_name: str) -> dict:
    """Read a known public repository, including projects archived since discovery."""
    _validate_name(full_name)
    project = _project(_get(f"repos/{full_name}"), history=False)
    project["release"] = None
    try:
        release = _get(f"repos/{project['full_name']}/releases/latest")
        tag = release["tag_name"]
        title = " ".join((release.get("name") or "").split())
        published = _timestamp(release.get("published_at"))
        if (
            tag and published
            and not release.get("draft")
            and not release.get("prerelease")
        ):
            project["release"] = {
                "at": published.date().isoformat(),
                "text": (title if tag in title else f"{tag} {title}".strip())[:140],
                "url": f"{project['url']}/releases/tag/{quote(tag, safe='')}",
            }
    except (RuntimeError, KeyError, TypeError, AttributeError):
        # GitHub also returns 404 for repositories without a published release.
        pass
    return project


def _repo_name(value):
    if not isinstance(value, str) or len(value) > 160:
        return None
    try:
        _validate_name(value)
    except RuntimeError:
        return None
    return value


def _network_node(item, kind="project"):
    """GitHub code results are compact and omit both visibility and counts."""
    if not isinstance(item, dict) or not (name := _repo_name(item.get("full_name"))):
        return None
    if item.get("private") or item.get("visibility") != "public":
        return None

    def count(field):
        n = item.get(field)
        return n if type(n) is int and 0 <= n < 2**53 else None

    def text(field):
        value = item.get(field)
        return value[:500] if isinstance(value, str) else ""

    license_info = item.get("license")
    license_id = license_info.get("spdx_id") if isinstance(license_info, dict) else None
    return dict(
        id=name.lower(), full_name=name, kind=kind, url="https://github.com/" + name,
        description=text("description"), language=text("language"),
        pushed_at=text("pushed_at"), archived=item.get("archived") is True,
        fork=item.get("fork") is True, stars=count("stargazers_count"),
        forks=count("forks_count"), open_issues=count("open_issues_count"),
        # watchers_count is a legacy alias for stars, not subscribers.
        watchers=count("subscribers_count"),
        license=license_id if isinstance(license_id, str) and license_id != "NOASSERTION" else "",
    )


def _readme_links(payload):
    """Extract outbound GitHub URLs without following or storing their contents."""
    if not isinstance(payload, dict) or payload.get("encoding") != "base64":
        raise ValueError
    content = payload.get("content")
    if not isinstance(content, str) or len(content) > 1_600_000:
        raise ValueError
    text = base64.b64decode("".join(content.split()), validate=True).decode(errors="replace")
    links = {}
    for match in re.finditer(r"https?://github\.com/([a-z0-9-]+/[\w.-]+)", text, re.I | re.ASCII):
        name = _repo_name(match[1].rstrip(".").removesuffix(".git"))
        if not name or name.split("/")[0].lower() in {
            "orgs", "users", "sponsors", "topics", "settings", "features", "marketplace",
            "collections", "search", "apps", "organizations", "login", "site", "about",
            "user-attachments",
        }:
            continue
        links.setdefault(name.lower(), name)
    return links.values()


def _direct_dependencies(payload):
    """Use only explicit root DEPENDS_ON edges with an identifiable GitHub origin."""
    doc = payload.get("sbom") if isinstance(payload, dict) else None
    if not isinstance(doc, dict) or not isinstance(doc.get("packages"), list):
        raise ValueError
    relations = doc.get("relationships")
    if not isinstance(relations, list):
        raise ValueError
    roots = {
        r["relatedSpdxElement"] for r in relations
        if r.get("relationshipType") == "DESCRIBES"
        and r.get("spdxElementId") == doc.get("SPDXID", "SPDXRef-DOCUMENT")
    }
    if not roots:
        raise ValueError
    direct = {
        r["relatedSpdxElement"] for r in relations
        if r.get("relationshipType") == "DEPENDS_ON" and r.get("spdxElementId") in roots
    }
    repos = {}
    for package in doc["packages"]:
        if package.get("SPDXID") not in direct:
            continue
        locators = [package.get("downloadLocation", "")]
        locators.extend(
            ref.get("referenceLocator", "") for ref in package.get("externalRefs", [])
            if ref.get("referenceType") == "purl"
        )
        for locator in locators:
            match = re.match(
                r"(?:pkg:(?:github|githubactions|golang/github\.com)/|(?:git\+)?https://github\.com/)"
                r"([a-z0-9-]+/[a-z0-9_.-]+)(?:[@/#?]|$)",
                unquote(locator), re.I | re.ASCII,
            )
            if match and (name := _repo_name(match[1].removesuffix(".git"))):
                repos.setdefault(name.lower(), (name, str(package.get("name") or name)[:150]))
                break
    return len(direct), list(repos.values())


def _search_references(name, code):
    # Only search an already confirmed public identifier, never local idea text.
    scope = "file" if code else "readme"
    params = urlencode({"q": f'"github.com/{name}" in:{scope} is:public', "per_page": 24})
    result = _get(("search/code?" if code else "search/repositories?") + params)
    if (
        not isinstance(result, dict)
        or result.get("incomplete_results") is True
        or not isinstance(result.get("items"), list)
    ):
        raise RuntimeError("GitHub 搜索结果不完整")
    found = []
    for item in result["items"]:
        if not isinstance(item, dict):
            continue
        repo = item.get("repository") if code else item
        if not isinstance(repo, dict) or repo.get("fork"):
            continue  # Forks frequently inherit a copy of the original README.
        if code and "visibility" not in repo and repo.get("private") is False:
            repo = dict(repo, visibility="public")  # is:public, compact code response
        node = _network_node(repo, "reference")
        if not node or node["id"] == name.lower():
            continue
        if code:
            url = item.get("html_url")
            if not isinstance(url, str) or not url.startswith(node["url"] + "/blob/"):
                continue
            found.append((node, url, str(item.get("path") or "Code")[:150]))
        else:
            found.append((node, node["url"] + "#readme", "README"))
    return found


def project_network(name):
    """Sample a single tracked project's GitHub neighborhood. No recursive crawls."""
    _validate_name(name)
    snapshot = _get(f"repos/{name}")
    center = _network_node(snapshot)
    if not center or center["id"] != name.lower():
        raise RuntimeError("只支持公开 GitHub 项目")
    center_id = center["id"]
    nodes = {center_id: center}
    edges, errors = {}, []

    def connect(other, kind, outbound, via, url, text=""):
        if not other or other["id"] == center_id:
            return
        key = other["id"]
        if key not in nodes or (nodes[key].get("stars") is None and other.get("stars") is not None):
            nodes[key] = other
        a, b = (center_id, key) if outbound else (key, center_id)
        edges.setdefault((a, b, kind), dict(
            source=a, target=b, kind=kind, via=via, url=url, text=text,
        ))

    def linked(repo, kind):
        # These are links in public metadata, not verified live repositories.
        return dict(id=repo.lower(), full_name=repo, url="https://github.com/" + repo, kind=kind)

    parent = _network_node(snapshot.get("parent"), "parent")
    connect(parent, "fork", False, "fork", center["url"])
    jobs = {
        "readme": lambda: _get(f"repos/{name}/readme"),
        "dependencies": lambda: _get(f"repos/{name}/dependency-graph/sbom"),
    }
    if center["forks"] != 0:
        jobs["forks"] = lambda: _get(f"repos/{name}/forks?per_page={_NETWORK_LIMIT}&sort=stargazers")
    if os.getenv("GITHUB_TOKEN", "").strip() or _logged_in_cli():
        jobs["code"] = lambda: _search_references(name, True)
    jobs["mentions"] = lambda: _search_references(name, False)
    with ThreadPoolExecutor(max_workers=3) as pool:
        requests = {key: pool.submit(job) for key, job in jobs.items()}
        for key, future in requests.items():
            try:
                result = future.result()
                if key == "forks":
                    if not isinstance(result, list):
                        raise ValueError
                    for item in result[:_NETWORK_LIMIT]:
                        node = _network_node(item, "fork")
                        if node:
                            connect(node, "fork", True, "fork", node["url"])
                elif key == "readme":
                    names = [n for n in _readme_links(result) if n.lower() != center_id]
                    center["readme_repos"] = len(names)
                    for repo in names[:_NETWORK_LIMIT]:
                        connect(linked(repo, "reference"), "reference", True,
                                "link", center["url"] + "#readme", "README")
                elif key == "dependencies":
                    total, repos = _direct_dependencies(result)
                    center["direct_packages"] = total
                    center["dependency_repos"] = len(repos)
                    for repo, package in repos[:_NETWORK_LIMIT]:
                        connect(linked(repo, "dependency"), "dependency", True,
                                "sbom", center["url"] + "/network/dependencies", package)
                else:
                    for node, url, path in result:
                        if sum(k == "reference" and b == center_id for _, b, k in edges) >= _NETWORK_LIMIT:
                            break
                        connect(node, "reference", False, key, url, path)
            except (RuntimeError, ValueError, KeyError, AttributeError, TypeError) as exc:
                message = str(exc) if isinstance(exc, RuntimeError) else "GitHub 项目数据不完整"
                errors.append({"source": key, "error": message})
    return {
        "nodes": list(nodes.values()), "edges": list(edges.values()), "errors": errors,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "limit": _NETWORK_LIMIT, "code_search": "code" in jobs,
    }
