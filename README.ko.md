# Idea Auto Collector

**Languages:** [English](README.md) | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)

Idea Auto Collector는 아이디어와 관련된 공개 GitHub 저장소와 연구 논문을 찾습니다. 로컬 칸반 보드에서 커밋, 릴리스, Crossref 레코드 변경 사항과 자체 연구 결정을 추적할 수 있습니다.

[홈페이지](https://vuiora.github.io/idea-auto-collector/) · [45초 영상 보기](https://vuiora.github.io/idea-auto-collector/#video) · [칸반 데모](https://vuiora.github.io/idea-auto-collector/demo/) · [사용자 가이드](idea_collector/static/usage.html) · [수동 설정](#수동-설정) · [관련 논문 추적](#관련-논문-추적) · [스크린샷](#스크린샷)

![GitHub, Zotero, Meld, Kanboard와 Idea Auto Collector의 프로젝트 조사 방식 비교.](docs/screenshots/feature-comparison.png)

[비교표와 출처 보기](docs/feature-comparison.md)

## 아이디어에서 근거 기반 기술 의사결정까지

이 프로젝트는 다음 다섯 가지 조사 질문을 지원합니다.

| 질문 | 프로젝트가 제공하는 것 | 사용자가 판단할 것 |
| --- | --- | --- |
| **이미 구현된 유사 프로젝트가 있는가?** | 아이디어에서 공개 GitHub 저장소를 검색하고 설명, README, 활동, 릴리스를 확인합니다. | 요구 사항과 라이선스에 실제로 맞는지. |
| **재사용할 가치가 있는 오픈소스는 무엇인가?** | 관련성과 최신성으로 후보를 정렬하고 RepoSim4Py로 로컬 재정렬하며 고정 커밋과 유사 모듈을 비교합니다. | 품질, 구조, 라이선스, 유지보수 비용과 통합 난이도. |
| **이 분야는 아직 유지보수되는가?** | 메타데이터, 커밋, 릴리스를 새로 고치고 활동 이력과 타임라인을 보존합니다. | 감당할 수 있는 유지보수 위험. 최근 활동은 보장이 아닙니다. |
| **관련 논문이나 기술 경로가 있는가?** | GitHub와 Crossref를 함께 검색하고 DOI, 초록, 날짜, 인용 수와 참고 DOI를 저장·갱신합니다. | 문제에 실제로 관련된 방법과 주장. 인용 수는 품질 판정이 아닙니다. |
| **계속할지, 방향을 바꿀지, 중단할지?** | 아이디어·프로젝트·논문을 연결하고 이력과 칸반 단계를 통해 판단 과정을 기록합니다. | 근거, 제약 조건과 실험에 따른 최종 결정. 자동 go/no-go 결정은 하지 않습니다. |

일반적인 흐름은 아이디어와 공개 검색어를 확인하고 GitHub와 Crossref를 검색한 뒤, 활동·논문·증거를 비교하고 로컬 보드에 결정을 기록하는 것입니다. 이 프로젝트는 자동 추천기가 아니라 판단 근거를 추적할 수 있는 로컬 우선 조사 작업 공간입니다.

## 주요 기능

- GitHub 공개 프로젝트와 Crossref 연구 논문 검색.
- 로컬 칸반 보드에서 아이디어, 프로젝트, 논문 관리.
- 커밋, 릴리스, 논문 메타데이터 및 인용 변화 추적.
- 선택 사항인 RepoSim4Py 로컬 순위 지정.
- 선택 사항인 OpenRouter 또는 OpenAI 모델 수집 및 기능 비교.
- 데스크톱 트레이, 네이티브 창 및 GitHub Actions 빌드 지원.

## GPT로 시작하기

추적할 프로젝트를 열고 로컬 파일과 터미널에 액세스할 수 있는 GPT 코딩 도우미에 영어 프롬프트를 붙여 넣으세요.

대시보드는 영어로 열립니다. 헤더의 언어 선택기에서 9개 언어 중 하나를 선택할 수 있으며 선택은 브라우저에 저장됩니다.

### 수동 설정

Python 3.10 이상이 필요합니다. 기본 애플리케이션에는 서드파티 런타임 의존성이 없습니다.

## 수동 설정

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

브라우저가 자동으로 열리지 않으면 [http://127.0.0.1:8766/](http://127.0.0.1:8766/)을 여세요.

## 명령

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --collect --rounds 1
python -m idea_collector --daily
```

## 스크린샷

All screenshot captions and alternative text are intentionally kept in English. Screenshot content is fictional and uses simulated activity and model responses.

![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png)

![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png)

## 테스트

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## 커뮤니티 및 라이선스

프로젝트는 [Apache-2.0](LICENSE) 라이선스를 사용합니다.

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

1. Choose **Set up OpenRouter** next to the board title. The guide also opens when you try an AI action that needs a key.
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
