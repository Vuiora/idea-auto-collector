"""Small, dependency-free configuration shared by the collector modules."""

import re

CATEGORIES = ("产品设计", "技术研究", "市场研究", "用户体验", "运营增长", "其他")
TOPICS = (
    "产品发现与需求",
    "技术趋势与工具",
    "用户研究与体验",
    "市场变化与竞品",
    "运营流程与增长",
)


def title_key(value: str) -> str:
    """Return a stable key used to de-duplicate human-entered titles."""

    return re.sub(r"[\W_]+", "", value.casefold())
