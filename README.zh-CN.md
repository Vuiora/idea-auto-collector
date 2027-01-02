# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector 会发现与你的想法相关的公开 GitHub 仓库和研究论文。你可以使用本地看板跟踪提交、发布和 Crossref 记录变化，并记录自己的研究决策。

[项目主页](https://vuiora.github.io/idea-auto-collector/?lang=zh) · [观看 45 秒视频](https://vuiora.github.io/idea-auto-collector/?lang=zh#video) · [试用看板演示](https://vuiora.github.io/idea-auto-collector/demo/) · [用户指南](idea_collector/static/usage.html) · [手动设置](#手动设置) · [关注相关论文](#关注相关论文) · [截图](#截图)

![用 GitHub、Zotero、Meld 和 Kanboard 做项目调研，与用 Idea Auto Collector 关联仓库、文献和看板的操作对比。](docs/screenshots/feature-comparison.zh-CN.png)

[查看文字版对比和资料来源](docs/feature-comparison.md) · [排查检索、项目关联和评分问题](docs/workflow-checks.zh-CN.md)

## 从想法到有证据的技术决策

本项目正是围绕以下五个技术调研问题设计的：

| 问题 | 项目提供的能力 | 仍需你判断的内容 |
| --- | --- | --- |
| **有没有类似项目已经实现？** | 根据想法搜索公开 GitHub 仓库，将结果关联到该想法，并查看项目描述、README 证据、活动和发布记录。 | 实现是否真正满足你的需求，以及许可证是否允许复用。 |
| **哪些开源项目值得复用？** | 按检索相关性和新鲜度排序，可选用 RepoSim4Py 本地重排；还可以比较已跟踪仓库或固定提交，并查看最接近的模块。 | 代码质量、架构、许可证、维护成本和集成难度是否可接受。 |
| **这个方向最近还有人在维护吗？** | 刷新仓库元数据、提交和 Release，保存活动历史并显示项目时间线；归档状态和长期无活动可作为风险证据。 | 你能接受多大的维护风险。近期活跃只是信号，不保证未来持续维护。 |
| **有没有相关论文或技术路线？** | 同时搜索 Crossref，保存 DOI、摘要、发表日期、引用次数和结构化参考文献 DOI，并支持刷新论文记录和本地比较。 | 哪些论文、方法和研究结论真正适合你的问题；引用次数不是质量结论。 |
| **应该继续、调整方向还是放弃？** | 将想法与项目、论文关联，保留检索历史和证据，比较备选方案，并用“评估、调研、验证、采用”等看板阶段记录进展。 | 结合证据、项目约束和实际实验做最终决定；本项目不会自动给出 go/no-go 结论。 |

典型流程：

1. 描述想法并检查将公开使用的检索词。
2. 同时搜索 GitHub 和 Crossref。
3. 查看项目活动、Release、论文、DOI 链接和证据历史。
4. 使用项目描述、模块或固定的公开提交比较项目或论文。
5. 在本地看板记录决定，并在方向变化时刷新证据。

因此，Idea Auto Collector 不是自动替你做决定的推荐器，而是一个本地优先、证据可追溯的技术调研和决策工作区。

## 主要功能

- 从 GitHub 搜索公开项目，从 Crossref 搜索研究论文。
- 使用本地 Kanban 看板管理想法、项目和论文。
- 从 Obsidian、Logseq 或 Markdown 目录追踪灵感和笔记变化。
- 跟踪提交、发布、论文元数据和引用变化。
- 可选使用本地 RepoSim4Py 进行项目和论文相似度排序。
- 可选使用 OpenRouter 或 OpenAI 进行模型驱动的收集和功能比较。
- 提供桌面托盘包、原生窗口和 GitHub Actions 构建流程。

## 开始使用 GPT

打开要跟踪的项目，在支持本地文件和终端的 GPT 编程助手中粘贴英文提示词。助手会在聊天中提问，并通过本地 API 执行请求。

仪表板默认使用英文。通过页眉语言选择器选择 9 种语言之一；浏览器会记住仪表板和用户指南的选择。已保存的想法、公开记录和模型响应保留其原始语言。

需要 Python 3.10 或更高版本。基础应用没有第三方运行时依赖。

## 桌面版下载

从 [GitHub Releases](https://github.com/Vuiora/idea-auto-collector/releases/latest) 下载 Windows、macOS 或 Linux 的 x64 或 ARM64 压缩包。解压后保留两个程序在同一目录。运行 `IdeaAutoCollector` 使用托盘，运行 `IdeaAutoCollectorWindow` 直接打开看板。Windows ARM64 版需要 Microsoft Edge WebView2 运行时。

窗口启动时会用「GitHub 版本周报」演示一条灵感如何关联四个项目和两篇论文，再汇入看板。演示数据不会写入本地数据库。按 `Esc` 或点击「跳过动画」可结束演示。系统开启「减少动态效果」时只展示静态标志。从托盘唤回已打开的窗口也不会重播。

### 首次启动

点击「一键配置并开始」，默认打开按跟进阶段分组的项目看板。你也可以选择「整理灵感」按来源查看灵感，或选择「追踪文献」打开论文时间轴。高级功能默认收在「更多工具」里，关闭「收起高级工具」即可让它们常驻。

首次打开时，快速配置还会提供「连接知识库和本地灵感」入口。点击「添加灵感目录并导入」，选择 Obsidian、Logseq 或 Markdown 目录并填写绝对路径，可以用 `#idea` 自动创建灵感。点击「导入对话灵感」，可以授权只读的对话目录，扫描后审核候选。

点击「跳过」或按 `Esc` 保留原布局。浏览器或桌面窗口会在本机记住选择。以后点击页面标题旁的「快速配置」可以重新选择，点击「使用引导」可以查看当前页面的操作步骤。直接打开指定页面时会优先显示该页面。

基础检索不需要模型密钥。需要 AI 搜集或云端比较时，再从「快速配置」进入 OpenRouter 设置。点击本地资料入口后才会打开目录配置表单，应用布局本身不会自动检索、扫描目录、部署项目或写入示例数据。

浅色、深色和柔和深色看板中，薄荷绿表示项目，淡紫色表示论文。跟进阶段依次使用灰色、湖蓝、淡紫和青绿，分别对应待评估、调研中、验证中和已采纳。

## 手动设置

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

如果浏览器没有自动打开，请访问 [http://127.0.0.1:8766/](http://127.0.0.1:8766/)。服务仅监听本机回环地址。

## 从知识库追踪灵感

1. 在笔记里加上 `#idea`。例如在 Obsidian 里新建 `版本周报.md`，写下「每周一汇总我关注的 GitHub 仓库更新。 #idea」。
2. 打开本地看板的**灵感库 → 知识库**，选择 Obsidian、Logseq 或 Markdown，填写本机目录的绝对路径，例如 `D:\Notes\Projects`。Logseq 需使用 Markdown 文件版图谱。
3. 点击**连接并扫描**。默认每篇带标签的新笔记创建一条灵感。也可以换成 `#灵感`，或清空标签后逐条选择**追踪**或**关联已有**。同名笔记需手动关联，已有灵感的标题和描述会保留。
4. 切换到**按跟进阶段**，把卡片拖到「调研中」。选择**最近跟进**排序，优先查看笔记或阶段有变化的灵感。打开卡片查看笔记来源和最近 50 条动态。点击**复制 Markdown**，即可将跟进记录、关联项目和论文粘贴回笔记。

本地服务运行期间，每 5 分钟只读扫描一次，也可以立即同步、暂停或断开。支持 UTF-8 的 `.md` 文件、Obsidian 的 `tags` 属性和 Logseq 的 `tags::`。移动笔记时，唯一的 `id` 属性可以帮助保留关联。没有 ID 时按原路径或唯一的相同文件内容识别。移除标签或删除笔记后，卡片和跟进阶段仍会保留。断开连接会清除该库的笔记索引、关联和笔记事件，保留已收录的灵感。

标题和最多 500 字的正文摘录保存在本机 SQLite。不会自动把新建的知识库灵感发送给大模型、GitHub 或 Crossref。要查找项目或文献，请先在灵感详情确认公开检索词。只读本地目录，跳过隐藏文件、链接和大于 2 MiB 的笔记。每次扫描最多读取 128 MiB、10,000 篇 Markdown 笔记和 50,000 个目录项，大型库请选子目录。GitHub Pages 静态演示没有本地目录访问功能。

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

## 测试

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## 社区与许可证

- [LINUX DO](https://linux.do/) — 真诚、友善、团结、专业的技术社区。
- 项目采用 [Apache-2.0](LICENSE) 许可证。

> The sections below are the complete English reference for the features described above.

## Collection commands

Select **Collect ideas** on the dashboard, enter the number of rounds and select **Start collection**. Track progress under **Runs**. Each round can add up to three ideas and searches both sources for each new idea immediately. Later rounds see earlier results. A failed round is recorded and the next round can still run. Previously tracked repositories and papers refresh once at the end.

Manual collection on the dashboard uses the session key first. Without it, manual collection uses the local OpenRouter comparison profile if configured, then `OPENROUTER_API_KEY`, then the regular daily settings. Each round makes a separate model request and can incur search charges. The existing schedule is unchanged.

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
python -m idea_collector --import-report output/ideas/2026-12-30.json
```

- `--sync` repeats pending GitHub and Crossref searches and refreshes tracked repositories and papers without a cloud model. Local ranking runs when the encoder is available.
- `--collect --rounds k` starts a manual collection of 1 to 10 rounds. Each round rereads current titles and public evidence, then skips duplicate ideas before matching.
- `--brief` prints local research topics, categories, titles and recent public GitHub activity. The `titles` field includes manual entries for local duplicate detection. Remove it before sharing the brief externally.
- `--daily --rounds k` runs the same collection for a scheduler. The default is one round. Both sources still refresh if model discovery fails.
- `--import-report` loads a UTF-8 JSON array, matches ideas against both sources and refreshes tracked records. Replace the placeholder URL and date in the [example report](docs/daily-report.example.json) with verified evidence.

## Optional model configuration

1. Choose **Quick setup → OpenRouter** or expand **More tools** and select **Set up OpenRouter** beside the board title.
2. [Create an OpenRouter key](https://openrouter.ai/settings/keys) or copy an existing one. Paste the complete value starting with `sk-or-v1-` into **OPENROUTER_API_KEY** and select **Use this key**.
3. Choose **Collect ideas** for model-driven discovery, or select OpenRouter/OpenAI inside **Compare features** when you want a cloud comparison. Setup only checks the format and endpoint locally. OpenRouter checks access when you run a cloud action.

The key is shared by tabs using this local dashboard server. It stays in server memory across page reloads. To remove it, select **OpenRouter configured** → **Remove session key** or restart the service. This restores any previous environment or local profile settings. The dashboard never saves the key to browser storage, SQLite or project files.

### Command line and scheduled jobs

Separate processes cannot use the dashboard session key.

Set `OPENROUTER_API_KEY` or `OPENAI_API_KEY` in the environment of the process running `--daily`. OpenRouter is preferred when both are set. Keep credentials out of project files. The collector selects the provider by key prefix.

| Provider | Key | Official base URL | Default model |
| --- | --- | --- | --- |
| OpenAI | OpenAI API key | `https://api.openai.com/v1` | `gpt-5.4-mini` |
| OpenRouter | `OPENROUTER_API_KEY` or a key starting with `sk-or-` | `https://openrouter.ai/api/v1` | `openai/gpt-6.3-astra` with low reasoning |

Leave `OPENAI_BASE_URL` unset or set it to the matching official URL. OpenRouter defaults to `openai/gpt-6.3-astra` with low reasoning. Override the model with `IDEA_COLLECTOR_MODEL` or the reasoning level with `IDEA_COLLECTOR_REASONING` when needed. Model and search charges may apply.

The discovery model receives topics, categories, public activity and titles from imported or seeded ideas. Manual titles and descriptions stay out of the discovery request. Public searches can include words drawn from your description or title. [Review the search terms](#choose-public-search-terms) before submitting a private idea.

### Feature comparison

**Compare features** runs separately from daily research. RepoSim4Py is selected by default and keeps project descriptions, module names and keywords on the local machine. OpenRouter and OpenAI remain optional cloud alternatives. Set `OPENROUTER_API_KEY` or `OPENAI_API_KEY` before selecting one of those providers. You can override the comparison model with `IDEA_COLLECTOR_MODULE_MODEL`.

Local analysis samples Python functions, docstrings, `requirements.txt` and README text at fixed public GitHub commits. It never executes repository code. A description or module comparison can fall back to the repository name and description if the sample is unavailable. A repository pair needs at least one shared view to receive a score. Paper comparisons use titles and available abstracts without downloading full text.

Review your project description, module names and keywords before selecting OpenRouter or OpenAI. These fields and public evidence are sent to the chosen service. Each cloud batch of up to ten records uses two model requests. The first summarizes your project and each repository or paper separately in one sentence of up to 1,000 characters each. The second compares the summaries and identifies relevant modules. Comparison results stay in this browser's local storage. Keyword screening works locally without an API key.

## Daily automation

Schedule `python -m idea_collector --daily` on the machine that holds the dashboard database. Alternatively, use `--brief` to prepare a report and run `--import-report`. The application does not install a scheduler. The `--schedule-note` option only changes the label shown on the dashboard.

Each report can contain zero to three ideas. Each idea needs a concrete HTTPS source URL and a publication date within the last 14 calendar days, including today. Related papers can be older. Duplicate titles and previously imported source URLs are skipped. Crossref uses its public API without a key. GitHub access uses `GITHUB_TOKEN` when present, then an authenticated `gh` CLI session if available, and otherwise the public API.

### Collect ideas from Codex, Claude or Antigravity conversations

1. Open **Inbox → Create task prompt** and select Codex, Claude or Antigravity.
2. Choose **Chat to set up a task**, set a daily time and paste the prompt into the project conversation. To configure the schedule yourself, choose **Task editor** and paste the task body into the client's local scheduler. Check the next run time in the client. Copying the prompt alone does not start a task.
3. Review suggestions in **Inbox**. The client summarizes up to three ideas raised by the user in the past 24 hours of authorized, visible project conversations. It passes the summaries to the local collector as UTF-8 JSON. Accept, edit, merge, ignore or delete each suggestion. Accepted ideas appear in **Ideas → By source → Conversations**.

If scheduled sessions cannot see the project conversation, open **Inbox → Add folder** and authorize a directory containing only the conversations you intend to scan. Choose **Scan approved folders** in the task dialog and select the folder source. The scheduling client and the source can differ. For example, Codex can run the local scanner on approved JSONL exports. The scanner includes all enabled folders of the selected type. It reads existing records on the first run, then checks for changes. This option uses local rules and stores redacted excerpts for review.

The local scanner supports Codex rollout files, Claude and Antigravity exports, and generic JSON or JSONL. Compressed `.zst` rollouts require Python 3.14+ or the optional `zstandard` module on older versions.

The generated command always includes `--expect-board`. For a custom database, append the same quoted `--db` path used by the dashboard. The task does not contact GitHub or Crossref, accept candidates or modify source code.

Accepted conversation ideas start with an empty query. Enter public keywords in the idea drawer and start a search to query GitHub and Crossref once. Automatic searches continue to skip these ideas. Previously linked public repositories and DOIs can still refresh by identifier. Conversation titles and descriptions stay out of model discovery.

The prompt tells the client to prefer a recurring task in the current project conversation. Client scheduling support and permissions vary by product version. The collector cannot grant access to another client's windows and does not create a scheduler on its own.

## Compare related projects

Open an idea in **Ideas** and select **Compare deployments** to preselect its matched repositories. You can also filter **Projects** and choose **Batch deploy**. This optional feature requires a local Linux Docker engine and [B1lli/swarm-it](https://github.com/B1lli/swarm-it). It does not use a model API or a paid worker pool.

1. Install the swarm-it skill under `~/.codex/skills`, `~/.claude/skills` or `~/.gemini/skills`. Alternatively, set `SWARM_IT_SCRIPT` to your trusted local copy of `skills/swarm-it/scripts/swarm_it.py` before starting the dashboard.
2. Choose 1–30 repositories and click **Preview plan**. Check the pinned GitHub commit links, images, resource warnings and planned checks. Use **Refresh all** if commit evidence is missing. A preview runs the local planner and checks Docker without downloading project code.
3. Only approve revisions you trust. Type **APPROVE DEPLOYMENT** and click **Approve and start**. A change to the selection or pinned revision requires a fresh preview. The collector downloads the approved public archives and any missing base images. It runs each project in a disposable container, with up to four containers per wave. Swarm-it checks current capacity before each wave.
4. Open **Deployments** to compare results, commit links and elapsed times. **Stop remaining deployments** stops new work while active containers finish. Refreshing repositories, moving cards and scheduled research cannot approve a batch.

| Environment | Offline check |
| --- | --- |
| Python | Start a root-level `app.py`, `server.py` or `main.py` and probe the homepage. Otherwise run unittest discovery. |
| JavaScript / TypeScript | Start a supported JavaScript entry point or run Node tests. TypeScript projects need runnable JavaScript or compatible tests. |
| Go | Run tests in the root Go module using dependencies available offline. |
| Other | Serve an existing `index.html` from the root, `dist`, `public` or `docs` directory and check for HTTP 2xx. |

The runner uses a non-root user, a read-only root filesystem, temporary storage and no container network access or host mounts. Each job allows a 24 MiB compressed archive, 1 CPU, 768 MiB of memory and 90 seconds for Docker. The runner skips unsupported layouts and does not install third-party dependencies or execute repository Dockerfiles. A passing smoke test only confirms the check shown in the table. Elapsed time includes download and container startup. No application stays online after verification.

## API

The local server serves the dashboard and JSON endpoints. Keep it on loopback. The API has no built-in login. `/api/state` includes saved ideas and `/api/conversations` includes local sources and pending candidates.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/state` | Read ideas, projects, papers, evidence, stages, runs and the latest 50 comparison batches |
| GET | `/api/paper-references` | Read cached reference DOIs by citing DOI for the Agentero map |
| POST | `/api/project-network` | Read or refresh one tracked repository's Agentero graph with `{"project":"owner/repo","refresh":true}` |
| POST | `/api/deploy/plan` | Preview selected tracked repositories with `{ "projects": ["owner/repo"] }` |
| POST | `/api/deploy/approve` | Approve the reviewed batch once with its ID and explicit confirmation |
| POST | `/api/deploy/cancel` | Stop scheduling further checks for a running batch by ID |
| GET | `/api/health` | Read the local process PID and instance identity |
| GET | `/api/model-config` | Read only the flags `configured`, `openrouter_configured` and `session` |
| GET | `/api/reposim` | Read whether the local RepoSim4Py encoder files and runtime packages are available |
| POST | `/api/model-config` | Set the current dashboard’s OpenRouter key from the same-origin setup form or remove it with `{"action":"clear"}` |
| GET | `/api/state/assistant` | Read projects, papers, stages and run status with conversation titles, all idea descriptions and search queries omitted |
| GET | `/api/conversations` | Read local conversation sources, pending candidates and the board fingerprint |
| GET | `/api/conversations/board` | Read only the board fingerprint used by client task prompts |
| GET | `/prompts.md` | Read the English prompt library as plain text |
| POST | `/api/keywords` | Submit `{"title":"Forecasting","detail":"Predict energy demand"}` to preview `query` and `terms` locally. This makes no external requests and writes nothing to the database. |
| POST | `/api/ideas` | Add one manual idea and start GitHub and Crossref searches |
| POST | `/api/knowledge` | 仅限本机同源。用 `list`、`connect`、`sync`、`pause`、`resume`、`disconnect` 管理目录，用 `track`、`link`、`unlink` 管理笔记，使用 `{"action":"history","idea_id":1}` 查看跟进记录。 |
| POST | `/api/collect` | Start a manual model collection with `{ "rounds": 1 }` through the local dashboard |
| POST | `/api/conversations/sources` | Add, enable, disable or remove an explicitly authorized local source |
| POST | `/api/conversations/scan` | Scan enabled local sources incrementally |
| POST | `/api/conversations/candidates` | Accept, edit, merge, ignore or delete one pending candidate |
| CLI | `--import-conversations CLIENT REPORT --expect-board BOARD` | Import a client JSON report from a file or standard input |
| CLI | `--scan-local --source SOURCE --expect-board BOARD` | Scan enabled folders for `codex`, `claude`, `antigravity`, `json` or `jsonl` |
| POST | `/api/module-comparisons` | Send `modules`, optional `brief` and up to ten tracked `projects` by repository name. `provider` defaults to `RepoSim4Py`. An optional tracked `reference` sets the baseline for repository comparisons. For papers, use `"kind": "paper"` and `papers` containing up to ten stored DOIs in place of `projects`. |
| POST | `/api/sync` | Send `{}` to refresh both sources or `{"source":"papers"}` for Crossref only. Add `"id":1` to repeat a single saved search. `{"id":1,"query":"workflow automation"}` saves public terms and searches both sources once. |
| POST | `/api/stage` | Save a stage with `{"kind":"idea","id":1,"stage":"调研中"}`. Use `project` with an `owner/repo` ID or `paper` with the stored DOI for other cards. |

Requests are accepted only from the same loopback origin. The dashboard escapes API text before rendering it and opens external evidence in a separate tab.

For manual entry, send a JSON object with `title` (up to 60 characters), `detail` (500), `category` and `query` (100). If `query` is missing or blank, `POST /api/ideas` extracts terms locally from the description and falls back to the title when no suitable terms remain. To use the title directly, set `query` to the title. Use the exact Chinese category and stage values returned by `GET /api/state/assistant`, even when the dashboard displays English labels.

A successful `POST /api/ideas` returns HTTP 202 with `idea` and `run` IDs. Find the run in `/api/state`, wait for `finished` and check `error`. Each project and paper lists linked idea IDs in `ideas`. The idea's `error` and `paper_error` track GitHub and Crossref failures separately. To retry only Crossref for a manual, imported or featured idea, send `{"source":"papers","id":1}` to `/api/sync` with its existing ID. Conversation ideas always require an explicit `query` for a new search.

## Project layout

`idea_collector/app.py` contains the loopback server and collection workflow. `store.py` manages SQLite migrations, validation, evidence history, similarity scores and Kanban stages. `config.py` defines the default topics and categories. `github.py` handles public repositories and `literature.py` handles Crossref searches and DOI updates. `reposim.py` loads the optional local encoder and extracts the four RepoSim4Py views. `association.py` performs local reranking and module comparisons. `model.py` handles web search and optional cloud comparisons through OpenAI and OpenRouter. `tools/setup_reposim.py` prepares the pinned ONNX encoder. `tools/generate_user_guide.py` is an optional wrapper around the open-source MIT-licensed OpenWiki generator; it writes source-grounded Markdown to `docs/openwiki/` and is not required at runtime. `static/` contains the dashboard, including the always-available bilingual `usage.html` entry. The optional seed file `examples.json` is empty by default and is read on first initialization.

### Optional AI documentation generation

The dashboard's **User guide** is maintained in the repository and does not require an AI service. For a generated, source-grounded developer wiki, install [OpenWiki](https://github.com/langchain-ai/openwiki) separately and run:

```powershell
npm install -g openwiki
python tools/generate_user_guide.py
```

The helper uses `--init` for a new `docs/openwiki/` directory and `--update` automatically when an existing OpenWiki index is present. Use `--init` to regenerate or `--update` to force an incremental refresh. OpenWiki credentials remain in its own local configuration; review generated Markdown and source claims before committing them. The collector itself still runs without Node.js, OpenWiki or a model API key.

## Tests

The tests use temporary databases and mocked network responses.

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## Community

- [LINUX DO](https://linux.do/) — 真诚、友善、团结、专业的技术社区。

## License and provenance

Idea Auto Collector is licensed under [Apache-2.0](LICENSE). The collector stores project links, activity summaries and paper metadata locally at runtime. Upstream repositories and publications retain their own licenses.
