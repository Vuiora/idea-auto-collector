"""Local RepoSim4Py comparisons and text-based extensions for public discovery."""

from __future__ import annotations

import math
import re
from concurrent.futures import ThreadPoolExecutor

from . import github, literature, reposim
from .locales import require_language

ENGINE = "RepoSim4Py"
MODEL = "UniXCoder-AdvTest"
# The same ordering is used for both sides of a repository comparison.
_VIEW_LIMITS = {"code": 12, "doc": 12, "requirement": 12, "readme": 24}
_INVALID_VECTORS = "RepoSim4Py encoder 返回向量格式无效"


def _embed(texts, *, width=None):
    """Validate the full batch before assigning vectors to inputs or pooling views."""
    vectors = reposim.embed(texts)
    if not isinstance(vectors, (list, tuple)) or len(vectors) != len(texts):
        raise reposim.RepoSimUnavailable(_INVALID_VECTORS)
    for vector in vectors:
        if not isinstance(vector, (list, tuple)) or not vector:
            raise reposim.RepoSimUnavailable(_INVALID_VECTORS)
        if width is None:
            width = len(vector)
        elif len(vector) != width:
            raise reposim.RepoSimUnavailable(_INVALID_VECTORS)
    return vectors


def _cosine(left, right):
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm = math.sqrt(sum(a * a for a in left) * sum(b * b for b in right))
    if not norm or not math.isfinite(norm) or not math.isfinite(dot):
        raise reposim.RepoSimUnavailable(_INVALID_VECTORS)
    return max(-1.0, min(1.0, dot / norm))


def _mean(vectors):
    return [sum(values) / len(vectors) for values in zip(*vectors, strict=True)]


def _metadata(item, papers):
    if papers:
        abstract = (item.get("abstract") or "").strip()
        return (item["title"] + "\n" + abstract).strip(), "abstract" if abstract else "title"
    description = item.get("description") or ""
    return (item["full_name"] + "\n" + description[:1000]).strip(), "repository"


def _score(query, records, papers):
    if not records:
        return []
    texts, bases = zip(*(_metadata(item, papers) for item in records))
    target, *vectors = _embed([query, *texts])
    return [
        dict(item, similarity={"score": _cosine(target, vector), "basis": basis})
        for item, basis, vector in zip(records, bases, vectors, strict=True)
    ]


def score_saved(query, records, *, papers):
    """Apply the source's normal query processing without searching or refreshing."""
    try:
        if papers:
            terms, _, matcher = literature._search_plan(query)
        else:
            _, terms, matcher = github._search_plan(query)
    except (RuntimeError, ValueError):
        return []
    if not terms or (papers and not literature._tokens(terms)):
        return []
    return _score(terms, [r for r in records if matcher.accepts(r)], papers)


def rerank(query, records, *, papers=False):
    """Stable text rerank of already validated candidates, before the result limit."""
    try:
        scored = _score(query, records, papers)
    except reposim.RepoSimUnavailable:
        # Ordinary source ranking still works without the optional runtime.
        return records
    return sorted(scored, key=lambda item: -item["similarity"]["score"])


def _pinned_sample(project):
    """Use only a server-side commit permalink belonging to this exact repository."""
    name = project["full_name"]
    prefix = f"https://github.com/{name}/commit/"
    # Direct search results keep the tip in activity_url. SQLite stores it as an event.
    events = (e.get("url") for e in project.get("events", []) if e.get("kind") == "commit")
    for url in (project.get("activity_url"), *events):
        if not isinstance(url, str) or not url.startswith(prefix):
            continue
        sha = url[len(prefix):]
        if not re.fullmatch("[0-9a-f]{40}", sha):
            continue
        try:
            files = github.public_snapshot(name, sha)
        except RuntimeError:
            return {}, None, "unavailable"
        parts = reposim.extract(files)
        views = {}
        for key, limit in _VIEW_LIMITS.items():
            # Sort by content as supplied by extract(), then sample across the
            # full range so large projects and repeated README boilerplate are bounded.
            values = [line for line in parts[key] if line.strip()]
            if len(values) > limit:
                values = [values[i * len(values) // limit] for i in range(limit)]
            if values:
                views[key] = values
        return views, url, None if views else "no_views"
    return {}, None, "no_commit"


def _pool(views, width):
    """One mean vector for each non-empty RepoSim4Py view."""
    vectors = _embed([text for values in views.values() for text in values], width=width)
    start = 0
    means = {}
    for key, values in views.items():
        stop = start + len(values)
        means[key] = _mean(vectors[start:stop])
        start = stop
    return means


def _join(views, size):
    # RepoSim4Py fills absent views with zeroes before concatenation.
    zero = [0.0] * size
    return [v for key in _VIEW_LIMITS for v in views.get(key, zero)]


def _measure(target, views):
    """A text target is projected onto each available view, not a second repo."""
    if "text" in views:
        return _cosine(target, views["text"]), {}
    size = len(next(iter(views.values())))
    source = target if isinstance(target, dict) else dict.fromkeys(views, target)
    scores = {key: _cosine(source[key], vec) for key, vec in views.items() if key in source}
    if not scores:
        return None, {}
    return _cosine(_join(source, size), _join(views, size)), scores


def _level(score):
    # Compatibility with the old badge color scale. The UI shows actual cosines.
    return -1 if score is None else sum(score >= cut for cut in (0.36, 0.54, 0.72))


def compare(brief, rules, records, *, papers=False, language="zh", reference=None):
    """Compare tracked public records. The brief and module rules never leave the host."""
    messages = require_language(language)
    modules = [f"{rule['name']}: {', '.join(rule['terms'])}" for rule in rules]
    # Load the local model before making any requests for public snapshots.
    vectors = _embed([*modules, *([brief] if brief and not reference else [])])
    width = len(vectors[0]) if vectors else None
    module_vectors = vectors[:len(modules)]
    ref_url = None
    if reference:
        ref_views, ref_url, _ = _pinned_sample(reference)
        if not ref_views:
            raise RuntimeError("无法读取参考仓库的公开样本，请更新项目或改用功能说明")
        target = _pool(ref_views, width)
        local = reference["full_name"]
    else:
        target = vectors[-1] if brief else _mean(module_vectors)
        local = brief or "\n".join(modules)
    if papers:
        samples = [({}, None, None)] * len(records)
    else:
        with ThreadPoolExecutor(max_workers=3) as pool:
            samples = list(pool.map(_pinned_sample, records))
    comparisons, results = {}, {}
    for record, (views, url, fallback) in zip(records, samples, strict=True):
        name = record["doi" if papers else "full_name"]
        text, basis = _metadata(record, papers)
        if reference or views:
            basis = "pair" if reference else "snapshot"
            means = _pool(views, width) if views else {}
        else:
            means = {"text": _embed([text], width=width)[0]}
        score, per_view = _measure(target, means) if means else (None, {})
        if score is None:
            reason = messages.no_views
        elif reference:
            reason = messages.pair
        else:
            reason = messages.brief if brief else messages.modules
        comparisons[name] = dict(
            local=local[:1000], external=text[:1000], level=_level(score), score=score,
            reason=reason, evidence=basis, views=per_view, samples={k: len(v) for k, v in views.items()},
            commit=url, reference=ref_url, fallback=fallback,
        )
        if score is None:
            # Do not suggest a "closest" module for an incomparable repository pair.
            results[name] = []
            continue
        matches = []
        for rule, vector in zip(rules, module_vectors, strict=True):
            value, breakdown = _measure(vector, means)
            matches.append(dict(
                name=rule["name"], score=value, level=_level(value), views=breakdown,
                reason=f"{messages.module_score} {value:.4f}",
            ))
        results[name] = sorted(matches, key=lambda row: -row["score"])[:3]
    return dict(provider=ENGINE, model=MODEL, effort=None, results=results, comparisons=comparisons)
