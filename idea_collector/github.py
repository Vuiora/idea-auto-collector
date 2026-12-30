"""Public GitHub project discovery and evidence for the idea tracker."""

from __future__ import annotations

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
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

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


def _keywords(query):
    if not isinstance(query, str) or not query.strip():
        raise RuntimeError("请填写项目检索关键词")
    query = " ".join(re.sub(r"[,，、；;]+", " ", query).split())
    if re.search(r"(?:is|visibility):(?:private|internal)|-is:public", query, re.I):
        raise RuntimeError("只支持公开 GitHub 项目")
    # GitHub combines unquoted terms with AND. Avoid adding the same term twice.
    if _PHRASES.search(query):
        translated = _PHRASES.sub(lambda m: f" {_KEYWORDS[m[0]]} ", query)
        words = re.sub(r"[\u3400-\u9fff。！？：、“”‘’（）]+", " ", translated).split()
        unique = {}
        for word in words:
            if re.search(r"[a-zA-Z0-9]", word):
                unique.setdefault(word.casefold(), word)
        query = " ".join(unique.values())
    if not query or len(query) > 220:
        raise RuntimeError("请填写 1 到 220 个字符的项目检索关键词")
    return query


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


def _http_error(code):
    if code in (403, 429):
        return RuntimeError("GitHub 访问受限，请稍后重试或配置 GITHUB_TOKEN")
    if code == 401:
        return RuntimeError("GitHub 凭据无效，请检查 GITHUB_TOKEN 或 gh 登录状态")
    if code == 404:
        return RuntimeError("找不到此公开 GitHub 项目")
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
                    raise _http_error(int(error["status"]))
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
        raise _http_error(exc.code) from None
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


def _add_commits(project, commits):
    """Keep the branch tip and sample up to five well-spaced historical dates."""
    by_day = {}
    for index, item in enumerate(commits):
        try:
            commit = item["commit"]
            title = commit["message"].strip().splitlines()[0][:180]
            when = commit["committer"]["date"]
            day = datetime.strptime(when, "%Y-%m-%dT%H:%M:%SZ").date()
            sha = item["sha"]
            if not re.fullmatch("[0-9a-f]{40}", sha):
                continue
        except (KeyError, IndexError, TypeError, AttributeError, ValueError):
            continue
        link = f"{project['url']}/commit/{sha}"
        if index == 0:
            project.update(activity=title, activity_url=link, activity_at=when)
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
    pushed = item.get("pushed_at") or ""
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
    """Find public projects, preferring recent pushes within GitHub's best matches."""
    if not isinstance(limit, int) or not 1 <= limit <= 10:
        raise RuntimeError("每次检索可返回 1 到 10 个项目")
    terms = _keywords(query)
    params = urlencode(
        {"q": terms + " is:public archived:false", "per_page": limit * 3}
    )
    result = _get("search/repositories?" + params)
    if not isinstance(result, dict) or not isinstance(result.get("items"), list):
        raise RuntimeError("GitHub 搜索结果不完整")
    now = datetime.now(timezone.utc)

    def score(entry):
        position, item = entry
        try:
            pushed = datetime.strptime(item["pushed_at"], "%Y-%m-%dT%H:%M:%SZ")
            age = (now - pushed.replace(tzinfo=timezone.utc)).days
        except (KeyError, ValueError, TypeError):
            age = 9999
        # Keep relevance primary while demoting stale high-ranking projects.
        return position + (0 if age <= 90 else 3 if age <= 365 else 9)

    items = [
        item
        for item in result["items"]
        if isinstance(item, dict)
        and not item.get("private")
        and not item.get("archived")
        and item.get("visibility") == "public"
    ]
    candidates = [item for _, item in sorted(enumerate(items), key=score)[:limit]]
    with ThreadPoolExecutor(max_workers=3) as executor:
        return list(executor.map(_project, candidates))


def refresh_project(full_name: str) -> dict:
    """Read a known public repository, including projects archived since discovery."""
    _validate_name(full_name)
    project = _project(_get(f"repos/{full_name}"), history=False)
    project["release"] = None
    try:
        release = _get(f"repos/{project['full_name']}/releases/latest")
        tag = release["tag_name"]
        title = " ".join((release.get("name") or "").split())
        date = release["published_at"][:10]
        if tag and date and not release.get("draft") and not release.get("prerelease"):
            project["release"] = {
                "at": date,
                "text": (title if tag in title else f"{tag} {title}".strip())[:140],
                "url": f"{project['url']}/releases/tag/{quote(tag, safe='')}",
            }
    except (RuntimeError, KeyError, TypeError, AttributeError):
        # GitHub also returns 404 for repositories without a published release.
        pass
    return project
