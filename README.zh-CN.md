# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector 会发现与你的想法相关的公开 GitHub 仓库和研究论文。你可以使用本地看板跟踪提交、发布和 Crossref 记录变化，并记录自己的研究决策。

[观看 45 秒视频](https://vuiora.github.io/idea-auto-collector/) · [试用看板演示](https://vuiora.github.io/idea-auto-collector/demo/) · [用户指南](idea_collector/static/usage.html) · [手动设置](#手动设置) · [关注相关论文](#关注相关论文) · [截图](#截图)

## 主要功能

- 从 GitHub 搜索公开项目，从 Crossref 搜索研究论文。
- 使用本地 Kanban 看板管理想法、项目和论文。
- 跟踪提交、发布、论文元数据和引用变化。
- 可选使用本地 RepoSim4Py 进行项目和论文相似度排序。
- 可选使用 OpenRouter 或 OpenAI 进行模型驱动的收集和功能比较。
- 提供桌面托盘包、原生窗口和 GitHub Actions 构建流程。

## 开始使用 GPT

打开要跟踪的项目，在支持本地文件和终端的 GPT 编程助手中粘贴英文提示词。助手会在聊天中提问，并通过本地 API 执行请求。

仪表板默认使用英文。通过页眉语言选择器选择 9 种语言之一；浏览器会记住仪表板和用户指南的选择。已保存的想法、公开记录和模型响应保留其原始语言。

需要 Python 3.10 或更高版本。基础应用没有第三方运行时依赖。\r?\n\r?\n## 手动设置

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

如果浏览器没有自动打开，请访问 [http://127.0.0.1:8766/](http://127.0.0.1:8766/)。服务仅监听本机回环地址。

## 常用命令

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
python -m idea_collector --import-report output/ideas/2026-12-30.json
```

## 截图

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

![Project details comparing two feature summaries and explaining the progress tracking match](docs/screenshots/feature-comparison.png)

## 测试

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## 社区与许可证

- [LINUX DO](https://linux.do/) — 真诚、友善、团结、专业的技术社区。
- 项目采用 [Apache-2.0](LICENSE) 许可证。
