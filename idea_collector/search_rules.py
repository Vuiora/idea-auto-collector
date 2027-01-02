"""Parse one saved query for both public sources. Apply explicit rules locally."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from itertools import product
from math import prod

from .conversations.redaction import redact_text

_PRIVATE = re.compile(
    r"""(?i)(?:is|visibility)\s*:\s*["']?(?:private|internal)|"""
    r"""-\s*(?:is|visibility)\s*:\s*["']?public"""
)
_SCOPE = r"(?i:name|description|readme|topics)"
_FILTER = re.compile(
    rf"-?(?i:in) *: *{_SCOPE}(?:,{_SCOPE})*(?=[\s,、;]|\Z)|"
    r"""-?[a-zA-Z][\w-]* *: *(?:"[^"]+"|'[^']+'|[^\s"|,、;]+)"""
)
_LEXEME = re.compile(
    rf'{_FILTER.pattern}|[+?-]?"[^"]*"|[^\s"|,、;]+|\||[\s,、;]+'
)
_BAD_RULE = "请检查检索规则中的引号、前缀和任选词"
_MAX_BRANCHES = 4


def _normalize(value):
    # A project slug such as time-series is useful evidence for "time series".
    if not isinstance(value, str):
        return ""
    return re.sub(r"[-_\s]+", " ", unicodedata.normalize("NFKC", value).casefold()).strip()


def _pattern(term):
    text = _normalize(term.strip('"'))
    left = r"(?<![a-z0-9])" if re.match("[a-z0-9]", text) else ""
    right = r"(?![a-z0-9])" if re.search("[a-z0-9]$", text) else ""
    return re.compile(left + re.escape(text) + right)


@dataclass
class SearchRules:
    # Each positive group contributes one term to a GitHub search. Only
    # explicitly constrained groups also require local metadata evidence.
    groups: list[tuple[str, ...]] = field(default_factory=list)
    required: list[tuple[str, ...]] = field(default_factory=list)
    filters: list[str] = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)
    preferred: list[str] = field(default_factory=list)

    def variants(self):
        return product(*self.groups)

    @property
    def positive(self):
        return [term.strip('"') for group in self.groups for term in group]

    @property
    def plain(self):
        return [group[0] for group in self.groups if group not in self.required]

    def matcher(self, *, papers=False, translate=None):
        return Matcher(self, papers, translate)


class Matcher:
    def __init__(self, rules, papers, translate):
        self.fields = ("title", "abstract") if papers else ("full_name", "description")

        def patterns(terms):
            return [_pattern(term) for term in terms] + (
                [_pattern(translate(term)) for term in terms if translate(term) != term]
                if translate else []
            )

        self.required = [patterns(group) for group in rules.required]
        self.excluded = patterns(rules.excluded)
        self.preferred = [patterns((term,)) for term in dict.fromkeys(rules.preferred)]

    def _text(self, item):
        # Do not match a phrase across two fields or use the repository owner.
        first, second = self.fields
        title = item[first]
        if first == "full_name":
            title = title.split("/", 1)[-1]
        return _normalize(title) + "\n" + _normalize(item.get(second) or "")

    def accepts(self, item):
        if not self.required and not self.excluded:
            return True
        text = self._text(item)
        return all(any(p.search(text) for p in group) for group in self.required) and not any(
            p.search(text) for p in self.excluded
        )

    def prioritize(self, items):
        """Sort by preferred term count, retaining semantic order within ties."""
        if not self.preferred:
            return items

        def hits(item):
            text = self._text(item)
            return sum(any(p.search(text) for p in group) for group in self.preferred)

        return sorted(items, key=hits, reverse=True)


def parse(query: str) -> SearchRules:
    """Accept plain terms, +required, "exact phrase", a|b, -excluded and ?preferred."""
    if not isinstance(query, str) or re.search(r"[\x00\ud800-\udfff]", query):
        raise ValueError("检索关键词格式无效")
    value = " ".join(unicodedata.normalize("NFKC", query).split()).replace("“", '"').replace("”", '"')
    if len(value) > 240:
        raise ValueError("检索关键词应为 1 至 240 个字符")
    if _PRIVATE.search(value):
        raise RuntimeError("只支持公开 GitHub 项目")
    if redact_text(value) != value or re.search(
        r"(?i)https?://|file:|\\|(?:api[_-]?key|token|password)\s*[:=]", value
    ):
        raise ValueError("检索关键词只能包含公开主题词")

    tokens = []
    cursor = 0
    local_prefix = ""
    for match in _LEXEME.finditer(value):
        if match.start() != cursor:
            raise ValueError(_BAD_RULE)
        cursor = match.end()
        token = match[0]
        if token[0] in " ,、;；":
            # A comma-separated list shares its local rule, including when the
            # comma is followed by whitespace. A space alone starts a new term.
            if not token.strip():
                local_prefix = ""
            continue
        token = "|" if token == "OR" else token
        if _FILTER.fullmatch(token):
            local_prefix = ""
        else:
            # A literal CLI flag in a local list must inherit its prefix. Quote
            # it so an exclusion cannot be mistaken for a standalone --flag.
            if local_prefix and token.startswith("--"):
                token = f'{local_prefix}"{token}"'
            elif local_prefix and token[0] not in "+-?|":
                token = local_prefix + token
            local_prefix = token[0] if token[0] in "-?" and not token.startswith("--") else ""
        tokens.append(token)
    if cursor != len(value):
        raise ValueError(_BAD_RULE)

    rules = SearchRules()
    index = 0
    while index < len(tokens):
        token = tokens[index]
        index += 1
        if _FILTER.fullmatch(token):
            rules.filters.append(re.sub(r" *: *", ":", token, count=1))
            continue
        prefix = token[0] if token[0] in "+-?" and not token.startswith("--") else ""
        choices = [token[len(prefix):]]
        while index < len(tokens) and tokens[index] == "|":
            if prefix in ("-", "?") or index + 1 >= len(tokens):
                raise ValueError(_BAD_RULE)
            choices.append(tokens[index + 1])
            index += 2
        if any(
            not re.search(r"\w", term) or term.startswith(("+", "?"))
            or (term.startswith("-") and not term.startswith("--"))
            or (":" in term and not term.startswith('"'))
            for term in choices
        ):
            raise ValueError(_BAD_RULE)
        if prefix == "-":
            rules.excluded.append(choices[0])
        elif prefix == "?":
            rules.preferred.append(choices[0])
        else:
            group = tuple(dict.fromkeys(choices))
            rules.groups.append(group)
            if prefix == "+" or len(choices) > 1 or token.startswith('"'):
                rules.required.append(group)

    if prod(map(len, rules.groups)) > _MAX_BRANCHES:
        raise ValueError("任选词组合最多 4 种，请精简检索条件")
    if not rules.groups and (rules.excluded or rules.preferred):
        raise ValueError("请至少填写一个正向检索词")
    excluded = {_normalize(term.strip('"')) for term in rules.excluded}
    if any(_normalize(term) in excluded for term in rules.positive):
        raise ValueError("检索词和排除词不能冲突")
    return rules
