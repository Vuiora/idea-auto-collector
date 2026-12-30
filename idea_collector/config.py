"""Small, dependency-free configuration shared by the collector modules."""

import re

CATEGORIES = ("仿真验证", "多机协同", "巡检作业", "地面控制", "飞行控制", "其他")


def title_key(value: str) -> str:
    """Return a stable key used to de-duplicate human-entered titles."""

    return re.sub(r"[\W_]+", "", value.casefold())
