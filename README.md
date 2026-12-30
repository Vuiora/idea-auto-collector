# Idea Auto Collector

Idea Auto Collector is a small local web application for turning daily public project updates into an actionable idea backlog.

It has three connected steps.

1. Enter an idea in the form, or import up to three ideas from a daily research report.
2. Search public GitHub repositories using the idea's query and save recent commits and releases as evidence.
3. Review ideas and projects in a Kanban board, a project timeline, or a table. Follow-up stages are saved in the local SQLite database.

The default seed shows drone simulation, inspection, multi-vehicle coordination, ground control, and flight-control examples. Replace the seed file or start with an empty database for another research area.

## Quick start

Requires Python 3.10 or newer. The runtime has no third-party dependencies.

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

Open [http://127.0.0.1:8766/](http://127.0.0.1:8766/) if the browser does not open automatically. The service listens on loopback only.

Useful commands.

```powershell
python -m idea_collector --sync
python -m idea_collector --brief
python -m idea_collector --daily
python -m idea_collector --import-report output/ideas/2026-12-30.json
```

`--sync` refreshes known public projects. `--daily` uses the OpenAI Responses API with the web search tool and requires `OPENAI_API_KEY`. It never sends the local database or secret values. The source-linked JSON report format is documented in [`docs/daily-report.example.json`](docs/daily-report.example.json). If the model is unavailable, a report can be prepared by another tool and imported with `--import-report`.

## Daily automation

The application does not install a scheduler. Use your operating system scheduler, GitHub Actions on a separate machine, or an existing assistant automation to run the daily command. A safe sequence is `--brief`, write a UTF-8 report, `--import-report`, then `--sync`.

Every imported model idea must have a concrete HTTPS source URL and a publication date in the most recent 14 calendar days. Existing titles and source URLs are de-duplicated. GitHub access uses `GITHUB_TOKEN` when present, otherwise an already authenticated `gh` CLI session, otherwise the public API.

## API

The local server serves the dashboard and JSON endpoints.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/state` | Read ideas, projects, evidence, stages, and runs |
| POST | `/api/ideas` | Add one manual idea and start GitHub matching |
| POST | `/api/sync` | Refresh projects, or send `{ "id": 1, "query": "drone simulation" }` to re-search one idea |
| POST | `/api/stage` | Save `{ "kind": "project"|"idea", "id": ..., "stage": "待评估"|"调研中"|"验证中"|"已采纳" }` |

Requests are accepted only from the same loopback origin. The dashboard escapes API text before rendering it and opens external evidence in a separate tab.

## Project layout

`idea_collector/app.py` contains the loopback server and collection workflow. `store.py` owns SQLite migrations, validation, evidence history, and Kanban stages. `github.py` handles public repository search and refresh. `model.py` is an optional, source-validated OpenAI web-search adapter. `static/` contains the dashboard. `examples.json` is an auditable seed dataset.

## Tests

The tests use temporary databases and mocked network responses.

```powershell
python -m unittest discover -s tests -v
ruff check .
```

## License and provenance

Original Idea Auto Collector code is Apache-2.0. The seed data contains links and summaries of public GitHub activity. It does not redistribute upstream repositories or their assets. See [`LICENSE`](LICENSE).

