# Idea Auto Collector

Idea Auto Collector is a small local web application for turning daily public project updates into an actionable idea backlog.

It has three connected steps.

1. Enter an idea in the form, or import up to three ideas from a daily research report.
2. Search public GitHub repositories using the idea's query and save recent commits and releases as evidence.
3. Review ideas and projects in a Kanban board, a project timeline, or a table. Follow-up stages are saved in the local SQLite database.

New databases start with an empty Kanban board. Select **录入第一条灵感** to add an idea. The six categories cover product design, technical research, market research, user experience, growth, and other work. Switch to **按跟进阶段** to drag cards between stages.

## Quick start

Requires Python 3.10 or newer. The runtime has no third-party dependencies.

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

Open [http://127.0.0.1:8766/](http://127.0.0.1:8766/) if the browser does not open automatically. The service listens on loopback only.

The default database in a source checkout is `data/ideas.sqlite3`. Upgrading preserves existing records. To keep a separate collection, pass the same `--db` path to the dashboard and each scheduled command. On Windows, `start.cmd` opens the default dashboard and reuses it if it is already running.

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

## Daily automation

Schedule `python -m idea_collector --daily` on the machine that holds the dashboard database. Alternatively, use `--brief` to prepare a report and run `--import-report`. The application does not install a scheduler. The `--schedule-note` option only changes the label shown on the dashboard.

Each report can contain zero to three ideas. Each idea needs a concrete HTTPS source URL and a publication date within the last 14 calendar days, including today. Duplicate titles and previously imported source URLs are skipped. GitHub access uses `GITHUB_TOKEN` when present, then an authenticated `gh` CLI session if available, and otherwise the public API.

## API

The local server serves the dashboard and JSON endpoints.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/state` | Read ideas, projects, evidence, stages, and runs |
| POST | `/api/ideas` | Add one manual idea and start GitHub matching |
| POST | `/api/sync` | Refresh projects, or send `{ "id": 1, "query": "workflow automation" }` to re-search one idea |
| POST | `/api/stage` | Save a stage, e.g. `{ "kind": "idea", "id": 1, "stage": "调研中" }`. Project cards use `"kind": "project"` and an `owner/repo` ID. |

Requests are accepted only from the same loopback origin. The dashboard escapes API text before rendering it and opens external evidence in a separate tab.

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

