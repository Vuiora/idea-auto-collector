"""Build editable public search suggestions locally, without a model or I/O."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

from .conversations.redaction import redact_text

# Keep phrases intact. Unknown topics are extracted separately from the prose.
_TOPICS = {
    "time series": "时间序列|时序|timeseries|time-series",
    "machine learning": "机器学习",
    "ai": "人工智能|artificial intelligence",
    "deep learning": "深度学习",
    "reinforcement learning": "强化学习",
    "neural network": "神经网络|neural networks",
    "multi-agent": "多智能体|多机|multi agent",
    "cooperative": "协作|协同|collaborative",
    "computer vision": "计算机视觉|机器视觉",
    "natural language processing": "自然语言处理|nlp",
    "llm": "大语言模型|大型语言模型|大模型|large language model|large language models|llms",
    "rag": "检索增强生成|retrieval augmented generation|retrieval-augmented generation",
    "agent": "智能体|agents",
    "knowledge graph": "知识图谱",
    "knowledge base": "知识库",
    "vector database": "向量数据库|向量库",
    "embedding": "嵌入向量|向量嵌入|embeddings",
    "database": "数据库",
    "workflow": "工作流|工作流程|workflows",
    "deployment": "部署|deploy",
    "product design": "产品设计",
    "team collaboration": "团队协作",
    "project tracking": "项目跟踪|项目进度|项目进度跟踪|跟踪项目进度|项目进展",
    "knowledge management": "知识管理",
    "keyword": "关键词|关键字|检索词|检索关键词|搜索关键词|keywords",
    "meeting": "会议|会议纪要|会议记录|会议录音|meetings",
    "note": "笔记|notes",
    "bookmark": "书签|收藏夹|bookmarks",
    "browser extension": "浏览器插件|浏览器扩展|browser plugin",
    "chat": "聊天记录|聊天|对话记录|对话式|对话",
    "calendar": "日历|日程管理|日程",
    "email": "邮件|电子邮件|emails",
    "todo": "待办|待办事项|to-do",
    "invoice": "发票|invoices",
    "receipt": "小票|收据|receipts",
    "expense": "收支|支出|记账|账单|expenses",
    "price": "商品价格|价格|物价|prices",
    "report": "报表|reports",
    "markdown": "markdown",
    "pdf": "pdf",
    "support ticket": "客服工单|工单|support tickets|help desk tickets",
    "user feedback": "用户反馈|客户反馈|customer feedback",
    "user experience": "用户体验",
    "market research": "市场调研|市场研究",
    "project management": "项目管理",
    "task management": "任务管理",
    "github": "github",
    "source code": "源代码|源码",
    "repository": "代码仓库|仓库|repositories|repos|repo",
    "release": "版本发布|发布版本|新版本|版本更新|发布记录|发布|releases",
    "commit": "代码提交|提交记录|commits",
    "dependency": "依赖关系|依赖|dependencies",
    "document": "文档|documents",
    "paper": "论文|文献|学术论文|papers|literature",
    "citation": "引用关系|引文|引用|citations",
    "podcast": "播客|podcasts",
    "subtitle": "字幕|subtitles",
    "image": "图像|图片|影像|照片|images|photos",
    "audio": "音频",
    "speech": "语音",
    "video": "视频",
    "video streaming": "视频传输|图像传输|数字图传|图传|视频流",
    "low latency": "低延迟|低时延|low-latency",
    "electricity": "用电量|电量|用电",
    "server": "服务器|servers",
    "web": "网页|网站",
    "spreadsheet": "电子表格|表格|spreadsheets",
    "excel": "excel",
    "text": "文本",
    "sensor": "传感器|传感器数据|sensors",
    "smart home": "智能家居|home automation",
    "iot": "物联网|internet of things",
    "raspberry pi": "树莓派|raspberrypi",
    "robot": "机器人|robots",
    "drone": "无人机|无人飞行器|uav|uavs|drones",
    "vehicle": "车辆|汽车|vehicles",
    "bridge": "桥梁|桥面|bridges",
    "weather": "天气|气象",
    "power": "电力|功率",
    "energy": "能源|能耗",
    "traffic": "交通|流量",
    "defect": "缺陷|瑕疵|defects",
    "sales": "销售量|销量|销售额",
    "log": "日志|logs",
    "kanban": "看板",
    "dashboard": "仪表盘|仪表板",
}
_METHODS = {
    "code review": "代码审查|代码评审|代码审核|code reviews",
    "forecasting": "预测|预报|forecast|predict|prediction|predicting",
    "anomaly detection": "异常检测|异常识别|异常监测|detect anomalies",
    "object detection": "目标检测|物体检测|detect objects",
    "speech recognition": "语音识别|语音转文字|语音转成文字|语音转文本|speech to text|speech-to-text",
    "face recognition": "人脸识别|面部识别|facial recognition",
    "data analysis": "数据分析|data analytics",
    "ocr": "文字识别|光学字符识别|光学文字识别",
    "semantic search": "语义检索|语义搜索",
    "semantic similarity": "语义相似度|语义相似性",
    "full text search": "全文检索|全文搜索|full-text search",
    "vector search": "向量检索|向量搜索",
    "question answering": "智能问答|问答",
    "sentiment analysis": "情感分析|情绪分析",
    "recommendation": "推荐系统|推荐算法|推荐",
    "similarity": "相似度|相似性|关联度|相似度计算|关联性分析|关联分析|相关程度|相似度排序|相似度分析",
    "clustering": "聚类|分群|分组|cluster|group similar|grouping",
    "classification": "分类|归类|classify",
    "segmentation": "分割|segment",
    "tokenization": "分词|tokenize",
    "summarization": "摘要生成|生成摘要|总结|摘要|汇总|summarize",
    "deduplication": "去重|查重|deduplicate",
    "watermark": "水印|watermarking",
    "translation": "翻译|translate",
    "extraction": "提取|抽取|提炼|extract",
    "keyword extraction": (
        "关键词提取|关键词提炼|提取关键词|总结关键词|提炼关键词|生成关键词|"
        "生成检索关键词|提取检索关键词|提炼检索关键词|总结检索关键词|extract keywords"
    ),
    "conversion": "转换|转成|转为|convert|converter",
    "visualization": "可视化|visualize|visualise|visualizing|visualising",
    "automation": "自动化|automate|automated",
    "inspection": "巡检|巡查|质检|inspect",
    "transport": "运输|搬运|吊运|配送|transportation",
    "control": "控制|控制器",
    "scheduling": "调度|排程|schedule",
    "notification": "通知|提醒|提醒事项|remind|reminder|reminders|notifications",
    "irrigation": "浇花|浇水|灌溉|watering",
    "monitoring": "监测|监控|monitor",
    "tracking": "跟踪|追踪|跟进|track",
    "detection": "检测|detect",
    "recognition": "识别|辨认|recognize",
    "search": "检索|搜索|retrieval|retrieve|searching",
    "analysis": "分析|analyze|analyse|analytics",
    "optimization": "优化|optimize",
    "simulation": "仿真|模拟|simulate",
}
_ZH_STOP = """
我想要 我们 想要 想做 想用 想法 希望 需要 计划 开发 构建 实现 设计 创建 搭建 尝试 解决
通过 利用 结合 基于 使用 用于 用来 可以 能够 支持 完成 进行 提供 帮助 提升 提高 改善 方便
一个 一些 一套 一种 一款 一项 这个 这些 相关 方向 项目 技术 工具 平台 系统 功能 软件 应用 产品
模型 方案 方法 算法 研究 问题 自动 实时 本地 在线 开源 公开 数据 内容 信息 结果 日常
自己的 个人 自己 只是 简单 东西 意思 有趣 有效 现在 不同 比较 资料 原始材料 辅助 助手
当作 做好 试试 随便 匿名 领域 区域 主要 实际 用途 例如 具体 没有 能否 试一下 一起 负责
普通 非常 最好 每周 每月 处理 运行 设备上 离线 外发 不要
打算 制作 定期 优先 尝试一下 找个 网上 线上 输入 手动 允许 并且 过程 情况 简化 找到 找出 高级 规则
灵感 创意 用户 开发者 根据 按照 描述 要求 生成 整理 收集 搜集 查找 关联 持续
给出 记录 中的 最新进展 最新 进度 显示 展示 多个 高效 减少 重复工作 需求 影响 环境 批量
标题 测试 测试标题 示例 普通标题 未命名 暂定 试验
未来 历史 过去 下周 明天 近期 最近 每天 以后 以及 对于 作为 针对 如何 查看 了解 更多
的 和 与 在 对 把 将 做 想 我 用 给 并 为 从 到 及 或 让 来 了 是 有 能 也 就 更
""".split()
_EN_STOP = """
a an the of and or to for from through with by into on in as at that this these it its
is are be would could should will can we i my our me want need like help build create
make find use using based implement develop new project idea research tool tools system
platform application app software useful simple similar so how what about some such
open source public local online real time automatic automatically data model models
method methods algorithm algorithms solution improve enable allow support provide
please try learn explore compare different spot only more catch best latest topic
design daily weekly monthly related projects ideas description generate then organize
""".split()

_ALIASES = {
    alias: phrase
    for phrase, variants in {**_TOPICS, **_METHODS}.items()
    for alias in (phrase, *variants.split("|"))
}
_ALIASES.update(dict.fromkeys(_ZH_STOP + _EN_STOP, ""))


def _alternatives(words):
    return "|".join(map(re.escape, sorted(words, key=len, reverse=True)))


_WORD = r"[a-z0-9+#_-]"
_PHRASE = re.compile(
    _alternatives(word for word in _ALIASES if not word.isascii())
    + rf"|(?<!{_WORD})(?:"
    + _alternatives(word for word in _ALIASES if word.isascii())
    + rf")(?!{_WORD})",
    re.I | re.ASCII,
)
_PRIVATE = re.compile(
    r"(?i)(?:私密|私有|私人|保密|机密|不公开|内部|内网|隐私|代号|联系人|姓名|名字|负责人|客户名|邮箱|电话|地址|"
    r"(?<![a-z])(?:private|internal|confidential|sensitive|contact|owner|author|"
    r"codename|name|named|token|password|secret|(?:api[ _-]?)?key)(?![a-z])|"
    r"密钥|密码|令牌|口令).*?(?=[,，。;；!?\n]|\.\s|$)"
)
_LOCATOR = re.compile(
    r"(?i)\[redacted_[a-z_]+\]|(?:sk-|akia)[a-z0-9_-]+|(?:[a-z0-9_.+-]*@|[a-z]+://|www\.|"
    r"[a-z0-9_.~-]*[/\\])[^\s,，。;；!\]\)]+|"
    r"[a-z0-9_-]+\.(?:[a-z0-9_-]+\.)*(?:com|net|org|io|dev|cn|edu|local|ai)\b|"
    r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b|[a-z0-9_-]{24,}|[a-z0-9]+(?:_[a-z0-9]+)+|"
    r"(?<![a-z0-9])[a-z][a-z0-9_-]*=[^\s,，。;；]+"
)
_TOKEN = re.compile(r"[\u3400-\u9fff]+|[a-zA-Z0-9]+(?:[.-][a-zA-Z0-9]+)*(?:\+\+|#)?|[^\s]")
_SURNAME = r"[赵钱孙李周吴郑王冯陈蒋沈韩杨朱秦许何吕张孔曹刘黄徐胡林郭马罗梁宋谢唐董]"
_NAME = re.compile(rf"(?:{_SURNAME}[\u3400-\u9fff]{{1,2}}){{1,2}}|[小老]{_SURNAME}")
_PEOPLE = re.compile(
    r"\b(?:(?:[Ff]riend|[Cc]olleague|[Dd]r\.|Mr\.|Ms\.) [A-Z][a-z]+(?: [A-Z][a-z]+)?"
    r"(?: and [A-Z][a-z]+(?: [A-Z][a-z]+)?)?"
    r"|[A-Z][a-z]+(?='s\b| (?:wants|asked|says|needs|requested)\b))\b"
)


def _unknown(fragment):
    """Keep short Han noun chunks and adjacent English terms between stop words."""
    words = []
    for token in [*_TOKEN.findall(fragment), ""]:
        if (
            2 <= len(token) <= 24 and token.isascii() and re.search("[a-zA-Z]", token)
            and not re.search(r"\d{4}", token)
        ):
            words.append(token)
            continue
        if words:
            # Avoid treating two consecutive personal names as a topic.
            if not any(a.istitle() and b.istitle() for a, b in zip(words, words[1:])):
                yield " ".join(words[:3]).casefold()
            words.clear()
        if 2 <= len(token) <= 8 and not token.isascii() and not _NAME.fullmatch(token):
            yield token


def _extract(text):
    if not isinstance(text, str):
        return
    # Give redaction a value boundary between adjoining Chinese sentences.
    text = redact_text(text.replace("。", "。 "))
    text = redact_text(unicodedata.normalize("NFKC", text))
    text = _PEOPLE.sub(" | ", _PRIVATE.sub(" | ", _LOCATOR.sub(" | ", text)))
    text = " ".join(re.sub(r"(?i)-based\b", " ", text).split())
    start = 0
    for match in _PHRASE.finditer(text):
        yield from _unknown(text[start:match.start()])
        phrase = _ALIASES[match[0].casefold()]
        if phrase:
            yield phrase
        start = match.end()
    yield from _unknown(text[start:])


# Less selective words are still useful alternatives, especially on their own.
_GENERAL = {
    "analysis", "repository", "document", "text", "multi-agent", "control",
    "recognition", "web", "email", "notification", "extraction",
}


def suggest(title: str, detail: str) -> dict:
    """Return a short AND query and up to eight alternatives for local review."""
    counts = Counter(_extract(detail))
    if not counts:
        return {"query": "", "terms": []}
    heading = list(_extract(title))
    ranked = sorted(
        counts,
        key=lambda p: (
            -(counts[p] + (p in heading)), p in _GENERAL,
            -(p in _TOPICS or p in _METHODS), -(" " in p),
        ),
    )
    # A subject and purpose usually retrieve more than an exhaustive list of
    # implementation details. Preserve useful alternatives for manual edits.
    # Unknown title fragments (e.g. an internal nickname) should not be
    # appended automatically to a useful standalone phrase in the description.
    choices = list(dict.fromkeys([*ranked, *(p for p in heading if p in _TOPICS or p in _METHODS)]))
    subjects = [p for p in choices if p not in _METHODS]
    methods = [p for p in choices if p in _METHODS]
    core = subjects[:1] + methods[:1]
    if len(core) == 1 and " " not in core[0]:
        core = [*core, *choices[1:2]]
    elif (
        len(subjects) > 1 and methods and all(" " not in p for p in core)
        and subjects[1] in counts and subjects[1] in _TOPICS and subjects[1] not in _GENERAL
        and len(subjects[1].split()) <= 2
    ):
        core.insert(1, subjects[1])
    query = list(dict.fromkeys(" ".join(core).split()))
    if core[-1] in _METHODS and " " in core[-1]:
        # Count shared words only once, in the method. Otherwise a subject
        # like "text" splits "full text search" and wastes a subject slot.
        method = core[-1].split()
        query = [word for word in query if word not in method] + method
        if len(query) > 4:
            query = query[-4:]
            core[0] = " ".join(query[:-len(method)])
    terms = list(dict.fromkeys(core + choices + heading))[:8]
    return {"query": " ".join(query), "terms": terms}
