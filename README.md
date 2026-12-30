# Idea Auto Collector

Idea Auto Collector tracks ideas alongside the public GitHub projects that can help you evaluate them. Describe a problem in your own words, find related repositories, and follow their commits and releases on a local Kanban board.

[Get started with GPT](#get-started-with-gpt) · [Manual setup](#manual-setup) · [Screenshots](#screenshots) · [Deployment checks](docs/deployment-reliability.md)

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

*The screenshots use fictional repositories, sample activity and simulated model responses. A new installation starts with an empty board.*

## Get started with GPT

Open the project you want to track in a GPT coding assistant with access to your local files and terminal. Paste either prompt as written. The assistant asks questions in chat and uses the collector's local API to carry out your request.

### Deploy the collector

```text
Deploy https://github.com/Vuiora/idea-auto-collector for my current project.
Inspect this project and its sibling <project-name>.idea-collector. Reuse its collector and database. If several databases fit, ask me to choose before starting. Preserve existing files, Git remotes and data.
If the collector is missing, clone it into that sibling folder. If an older checkout lacks --ensure, use a separate current checkout with the original database. Never overwrite a folder or stop another app.
From the collector checkout, use Python 3.10 or newer to run
python -X utf8 -m idea_collector --ensure --port 8766
For an existing database, append --db with its quoted absolute path. Use the returned port even if it differs from 8766.
Check the database path and dashboard URL. Match the PID and instance to /api/health and verify /api/state and /prompts.md. If a check fails, report the failure. Otherwise give me the URL, database, PID, working directory and exact restart command.
Ask whether I want to capture an idea, review the board or schedule research. Wait for my answer before collecting or scheduling.
```

### Add an idea and search GitHub

```text
Add an idea to this project's Idea Auto Collector and automatically
search for related public GitHub repositories. Guide me in English.

Idea description — Ask me to describe my idea first. Wait for my answer.
Idea title — Automatically summarize my description in a short title.
Research area — Ask me which area fits. If I'm unsure, infer it from my description.
Search keywords — Ask me which keywords to use. If I'm unsure, derive two
or three public English search terms from my description.

Keep any answers I've already given. Check for duplicates, save the idea
once and wait for matching to finish. Show me the saved fields, repository
links and latest activity. Report any errors.
Start by asking me what I would like to build, improve, or investigate.
```

For example, you might say “I want to group similar support tickets so we can spot recurring bugs. I'm not sure about the category or keywords.” The assistant could title it **Group support tickets by recurring bug**, choose **Technical research**, and search GitHub for `support ticket clustering`.

### Manage the collection after setup

Choose **GPT prompts** on the dashboard or open the [English prompt library](idea_collector/static/prompts.md). Copy a prompt to research a topic, set up daily collection, refresh projects, refine a search, move a card, review the board or retry a failed search. Copying a prompt only copies the instructions. You decide when to send them to your assistant.

The assistant handles the conversation. The collector saves ideas, matches public repositories and tracks activity. Manual entry and GitHub matching work without a model API key.

## Manual setup

Requires Python 3.10 or newer. The runtime has no third-party dependencies.

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

Open [http://127.0.0.1:8766/](http://127.0.0.1:8766/) if the browser does not open automatically. The service listens on loopback only.

New databases start with an empty Kanban board. Select **录入第一条灵感** to add an idea. The six categories cover product design, technical research, market research, user experience, growth, and other work. Switch to **按跟进阶段** to drag cards between stages. The timeline and table show public activity for the same projects.

The default database in a source checkout is `data/ideas.sqlite3`. Upgrading preserves existing records. To keep a separate collection, pass the same `--db` path to the dashboard and each scheduled command. On Windows, `start.cmd` opens the default dashboard and reuses it if it is already running.

GPT deployment uses `python -X utf8 -m idea_collector --ensure --port 8766`. It prints a verified JSON record and chooses another loopback port if needed. Read `database`, `url`, `pid`, `instance` and `restart` from that record.

## Screenshots

### From an idea to a project comparison

Suppose you want a weekly digest of new releases. Select **录入灵感**, describe what you need and search for `github release digest`. Select **关联分析** to compare the tracked repositories with your project. Open a card to see which features overlap and what you would still need to build.

| Capture the idea | Review the comparison |
| --- | --- |
| ![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png) | ![Project details comparing two feature summaries and explaining the progress tracking match](docs/screenshots/feature-comparison.png) |

### Track your decisions

In **灵感库**, choose **按跟进阶段**. Drag an idea from evaluation to research, validation or adoption. Updating a repository leaves your decision in place.

![Ideas grouped into four follow-up stages with a stage selector on each card](docs/screenshots/idea-stages.png)

### Compare activity over time

In **项目全景**, choose **时间轴** to see when each project shipped a release. Select a commit or release marker to open its source on GitHub.

![Twelve months of project history with commit markers and labeled release versions](docs/screenshots/project-timeline.png)

## Collection commands

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --daily
python -m idea_collector --import-report output/ideas/2026-12-30.json
```

- `--sync` repeats pending GitHub searches and refreshes known projects without using a model.
- `--brief` prints local research topics, categories, titles and recent public activity. The `titles` field includes manual entries for local duplicate detection. Remove it before sharing the brief externally.
- `--daily` runs one web search and collection cycle using the configured model. It also updates GitHub projects if model discovery fails.
- `--import-report` loads a UTF-8 JSON array and runs project matching and refresh in the same command. Replace the placeholder URL and date in the [example report](docs/daily-report.example.json) with verified evidence.

## Optional model configuration

Set `OPENAI_API_KEY` in the environment of the process running `--daily`. Keep credentials out of project files. The collector selects the provider by key prefix.

| Provider | Key | Official base URL | Default model |
| --- | --- | --- | --- |
| OpenAI | OpenAI API key | `https://api.openai.com/v1` | `gpt-5.4-mini` |
| OpenRouter | Key starting with `sk-or-` | `https://openrouter.ai/api/v1` | `openai/gpt-5.4-mini` |

Leave `OPENAI_BASE_URL` unset or set it to the matching official URL. Use `IDEA_COLLECTOR_MODEL` to choose a compatible model with web search. Model and search charges may apply.

The model receives topics, categories, public activity and titles from imported or seeded ideas. Manual titles and descriptions stay out of the model request. GitHub receives the search terms, which default to the title if you leave the query blank. Enter explicit public keywords for private ideas.

### Feature comparison

**关联分析** runs separately from daily research. Set `OPENROUTER_API_KEY` for OpenRouter or `OPENAI_API_KEY` for OpenAI before starting the dashboard. You can override the comparison model with `IDEA_COLLECTOR_MODULE_MODEL`.

Review your project description, module names and keywords before starting. The dashboard sends these fields and public repository information to the selected provider. Each batch of up to ten repositories uses two model requests. The first summarizes each project's main function in one sentence of up to 1,000 characters. The second compares the summaries and identifies relevant modules. Results stay in this browser's local storage. Keyword screening works locally without an API key.

## Daily automation

Schedule `python -m idea_collector --daily` on the machine that holds the dashboard database. Alternatively, use `--brief` to prepare a report and run `--import-report`. The application does not install a scheduler. The `--schedule-note` option only changes the label shown on the dashboard.

Each report can contain zero to three ideas. Each idea needs a concrete HTTPS source URL and a publication date within the last 14 calendar days, including today. Duplicate titles and previously imported source URLs are skipped. GitHub access uses `GITHUB_TOKEN` when present, then an authenticated `gh` CLI session if available, and otherwise the public API.

## Compare related projects

Open an idea in **灵感库** and select **部署比较** to preselect its matched repositories. You can also filter **项目全景** and choose **批量部署**. This optional feature requires a local Linux Docker engine and [B1lli/swarm-it](https://github.com/B1lli/swarm-it). It does not use a model API or a paid worker pool.

1. Install the swarm-it skill under `~/.codex/skills`, `~/.claude/skills` or `~/.gemini/skills`. Alternatively, set `SWARM_IT_SCRIPT` to your trusted local copy of `skills/swarm-it/scripts/swarm_it.py` before starting the dashboard.
2. Choose 1–30 repositories and click **生成排程预览**. Check the pinned GitHub commit links, images, resource warnings and planned checks. Use **更新项目** if commit evidence is missing. A preview runs the local planner and checks Docker without downloading project code.
3. Only approve revisions you trust. Type **批准部署** and click **批准并开始**. A change to the selection or pinned revision requires a fresh preview. The collector downloads the approved public archives and any missing base images. It runs each project in a disposable container, with up to four containers per wave. Swarm-it checks current capacity before each wave.
4. Open **部署比较** to compare results, commit links and elapsed times. **停止后续部署** stops new work while active containers finish. Refreshing repositories, moving cards and scheduled research cannot approve a batch.

| Environment | Offline check |
| --- | --- |
| Python | Start a root-level `app.py`, `server.py` or `main.py` and probe the homepage. Otherwise run unittest discovery. |
| JavaScript / TypeScript | Start a supported JavaScript entry point or run Node tests. TypeScript projects need runnable JavaScript or compatible tests. |
| Go | Run tests in the root Go module using dependencies available offline. |
| Other | Serve an existing `index.html` from the root, `dist`, `public` or `docs` directory and check for HTTP 2xx. |

The runner uses a non-root user, a read-only root filesystem, temporary storage and no container network access or host mounts. Each job allows a 24 MiB compressed archive, 1 CPU, 768 MiB of memory and 90 seconds for Docker. The runner skips unsupported layouts and does not install third-party dependencies or execute repository Dockerfiles. A passing smoke test only confirms the check shown in the table. Elapsed time includes download and container startup. No application stays online after verification.

## API

The local server serves the dashboard and JSON endpoints.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/state` | Read ideas, projects, evidence, stages, runs and the latest 50 comparison batches |
| POST | `/api/deploy/plan` | Preview selected tracked repositories with `{ "projects": ["owner/repo"] }` |
| POST | `/api/deploy/approve` | Approve the reviewed batch once with its ID and explicit confirmation |
| POST | `/api/deploy/cancel` | Stop scheduling further checks for a running batch by ID |
| GET | `/api/health` | Read the local process PID and instance identity |
| GET | `/prompts.md` | Read the English prompt library as plain text |
| POST | `/api/ideas` | Add one manual idea and start GitHub matching |
| POST | `/api/module-comparisons` | Compare up to ten tracked repositories with the supplied project brief and module list |
| POST | `/api/sync` | Refresh projects, or send `{ "id": 1, "query": "workflow automation" }` to re-search one idea |
| POST | `/api/stage` | Save a stage, e.g. `{ "kind": "idea", "id": 1, "stage": "调研中" }`. Project cards use `"kind": "project"` and an `owner/repo` ID. |

Requests are accepted only from the same loopback origin. The dashboard escapes API text before rendering it and opens external evidence in a separate tab.

For manual entry, send a JSON object with `title` (up to 60 characters), `detail` (500), `category` and `query` (100). Use the exact category value returned by `GET /api/state`. The dashboard uses Chinese category and stage labels. Assistants can present the options in English and send the original values to the API.

A successful `POST /api/ideas` returns HTTP 202 with `idea` and `run` IDs. Find the matching run in `/api/state`, wait for `finished` and check `error`. A project's `ideas` array contains the IDs it matches. If GitHub fails after saving, retry with `/api/sync` and the existing idea ID.

## Project layout

`idea_collector/app.py` contains the loopback server and collection workflow. `store.py` manages SQLite migrations, validation, evidence history and Kanban stages. `config.py` defines the default topics and categories. `github.py` handles public repository search and refresh. `model.py` handles web search through OpenAI and OpenRouter. `static/` contains the dashboard. The optional seed file `examples.json` is empty by default and is read on first initialization.

## Tests

The tests use temporary databases and mocked network responses.

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## Community

- [LINUX DO](https://linux.do/) — 真诚、友善、团结、专业的技术社区。

## License and provenance

Idea Auto Collector is licensed under [Apache-2.0](LICENSE). Public project links and activity summaries are collected locally at runtime. Upstream repositories retain their own licenses.

