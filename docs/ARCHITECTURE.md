# Architecture

The collector keeps public evidence and user-managed follow-up stages in the same local SQLite database.

```text
form / report / model discovery ----> ideas <---- reviewed inbox candidates
                                        |
                          +-------------+-------------+
                          |                           |
                matches + project_similarities  paper_matches + paper_similarities
                          |                           |
            GitHub -> projects + events    Crossref -> papers + paper_events
                          |                           |
                          +--------- local API -------+
                                        |
                       Kanban / timeline / table / paper map
```

## Runtime flow

`POST /api/keywords` passes `title` and `detail` to `keywords.suggest(title, detail)` and returns only `query` and `terms`. The rule-based preview makes no external requests or database writes. The title, description and query limits are 60, 500 and 100 characters. The new idea form refreshes suggestions as the description changes until the user edits the keywords. **Extract keywords** fills the field on demand, including for saved ideas, without starting a search.

For a manual idea, `POST /api/ideas` uses the supplied `query`. An omitted or blank query triggers local extraction from the description, with the title as a fallback. If the user deliberately clears the new idea form's keyword field, the browser submits the title as the query. For an existing idea, the user reviews and submits the new terms via `POST /api/sync`.

`Radar.start` opens a run. `app.collect` searches GitHub and Crossref independently for up to three matches per source per idea. Saving a manual idea starts both searches for that idea. Report imports prioritize newly added ideas. Manual and daily model runs match each round's new ideas immediately, then rotate through pending searches and refresh repositories and DOIs known at the start of the run. Searches and updates commit independently. A failure in one source preserves earlier matches and the other source's results.

`--sync` and **Refresh all** query both sources without a cloud model. Local ranking runs when the encoder is available. **Papers → Refresh papers** sends `{"source":"papers"}` to `POST /api/sync` and skips GitHub. Adding an `id` retries one manual, imported or featured idea and skips the full refresh. `searched` and `error` track GitHub searches, while `paper_searched` and `paper_error` track Crossref.

`search_rules.py` parses the saved query for both sources. It supports plain terms, required words (`+forecasting`), exact phrases (`"time series"`), exclusions (`-tutorial`), alternatives (`energy|weather`) and optional preferences (`?probabilistic`). Queries with more than four combinations are rejected. GitHub retains qualifiers such as `language:Python stars:>50` and searches each combination. Crossref gets one search. Exclusions and preferences stay local. The collector checks repository names and descriptions or paper titles and available abstracts. Only eligible candidates reach RepoSim4Py for reranking. Preference matches affect selection without changing the cosine score.

`github.py` accepts public `owner/repository` names only. Search results are filtered for public, unarchived repositories, then reranked by `association.py` with the local RepoSim4Py encoder when configured. A result can contain a default-branch commit, an immutable URL, and a small set of dated history events. Refresh uses the latest commit and published release when available.

`literature.py` removes GitHub qualifiers from public topic terms and searches Crossref anonymously. It checks dates and title or abstract matches, deduplicates candidates by DOI and title, then reranks them with the local encoder before applying the result limit. The adapter serializes Crossref requests and refreshes tracked metadata by DOI. A normalized DOI identifies one `papers` row across many `paper_matches`. `paper_events` records publication, metadata deposits and observed citation-count changes separately. Partial publication dates retain their original precision. No full text is fetched.

Search scores belong to an idea and one repository or DOI. A keyword change clears only that idea's search scores, timestamps and errors for both sources. Late responses for older keywords are discarded and excluded from the run totals. Historical matches and Kanban stages survive. Without a new score, an unchanged query keeps its most recent successful score.

When planning the backlog, bulk runs skip ideas with an active single-idea request or one started after the bulk run began. After a Crossref outage, the failed request records its error. The remaining searches count as deferred and keep their previous status and queue position.

AI suggestions can cite a GitHub repository or a page inside it. The store indexes the exact owner and repository name separately from the original evidence URL and links the two records in either insertion order. Opening an older database backfills the index and missing links once. A repository refresh uses the latest nonempty description.

The Agentero map loads `static/agentero.mjs` and `GET /api/paper-references` on demand. `paper_references` stores citing and cited DOIs separately from the board state. Targets outside the library can contribute to similarity without creating tracked papers. The browser averages normalized overlaps of reference lists and in-library citing works across available channels. Direct citation arrows come only from DOI evidence. Optional local idea links are dashed, never shown as direct citations.

The Projects Agentero view uses `POST /api/project-network` for one tracked repository at a time. `github.project_network` keeps forks, references and direct dependencies as separate directed edge types. Forks are sampled from GitHub's fork endpoint; references come from code/README search or outbound README links; dependencies are restricted to direct SBOM relationships whose package metadata identifies a GitHub repository. Missing sources are returned as errors rather than converted into inferred edges. SQLite snapshots in `project_networks` are reused for six hours without errors or ten minutes after a partial failure. The UI permits a dashed same-idea link only as local context.

The dashboard loads the local Driver.js stylesheet (`static/driver.css`) with the page and imports `static/driver.mjs` when a guide is opened. `ideas.js` builds numbered steps for Projects, Papers, Ideas and Inbox, including the shared **Add idea** entry, and skips missing targets. All four pages and their views share one `localStorage` flag (`ideaCollector.guide.seen`), set when the first popover renders so reloading mid-tour does not restart it. Older per-page and per-view completion or dismissal records also count. If storage is unavailable, the in-memory flag prevents repeats until reload. The **Guide** button replays the current tour on demand and is hidden on Runs and Deployments. Replaying the guide never starts collection, model requests, conversation scans or deployments.

The heading area also exposes a permanent **User guide** link to `static/usage.html`. It is a static nine-language manual rather than a tour, so it remains available after the one-time popover has been dismissed. `i18n.js`, `guide-locales.js` and `usage.js` share the browser language preference across the dashboard and guide. `tools/generate_user_guide.py` optionally invokes the MIT-licensed OpenWiki CLI to generate source-grounded Markdown under `docs/openwiki/`; the dashboard has no runtime dependency on Node.js or OpenWiki.

## Association and model requests

A search score measures a match to one idea's keywords. The detail panel shows the separate feature comparison regardless of sort order. Saving module settings retains comparisons with the same module rules, candidate evidence and baseline. A pinned repository comparison depends on the reference commit instead of the text brief. For new cloud analyses, an explicit insufficient-evidence summary on either side forces level `-1` and suppresses module suggestions.

`reposim.py` loads a UniXCoder-AdvTest ONNX encoder from `data/reposim/encoder` or the `encoder` directory under `IDEA_COLLECTOR_REPOSIM_ROOT`. The collector extends RepoSim4Py with text comparisons for discovery. `association.rerank` compares the query with repository names and descriptions or with paper titles and available abstracts. Missing encoder assets leave ordinary source ordering intact and never produce placeholder scores. The local path never executes repository code or sends the project brief, module rules or private notes to a cloud service.

For repository comparisons, `github.public_snapshot` rechecks public visibility and reads up to six Python files, one requirements file and one README from a pinned commit. Each file must be at most 128 KiB and match its Git blob ID. `association.py` averages vectors for up to 12 functions, 12 docstrings, 12 requirements and 24 README lines. For a `reference` repository it concatenates the four mean vectors, fills missing views with zeroes and computes the cosine against each candidate. Two repositories with no views in common receive no score. For a text comparison, the brief or mean module vector is repeated across the available views. If no sample is available the response identifies the fallback to repository metadata. Each individual module is also scored against the candidate.

The optional OpenRouter guide submits a key to the loopback server via same-origin `POST /api/model-config`. The server checks its format and endpoint locally. `GET /api/model-config` returns only configuration flags. The browser can remember that the user skipped the guide. It never saves the key in browser storage.

Each `DashboardServer` keeps its own temporary key in memory. Manual collection and OpenRouter comparisons use the active key when a job starts. Clearing it or closing the server restores the previous configuration for future requests. Independent command-line jobs and child processes never inherit this temporary key.

`model.py` sends an optional Responses API request to the official OpenAI or OpenRouter endpoint selected by the key. A conflicting base URL stops the request. The key is sent only in the Authorization header. Model discovery uses public titles from the brief. All titles, including manual ones, participate in local duplicate detection.

Discovery requires evidence of a completed web search. An idea must cite a search result or an inline URL citation. On OpenRouter, GitHub links come from references to dated public commits and releases in the local brief. The adapter resolves those references locally and checks their dates. It accepts up to three distinct ideas dated within the last 14 calendar days. Related papers can predate this window. External JSON reports bypass the model, so the report author must verify their source links and publication dates before import.

**Compare features** calls `POST /api/module-comparisons` with a provider, project brief, module rules and up to ten tracked identifiers. RepoSim4Py is the default provider. A local paper batch uses `kind` set to `paper` and a `papers` array of DOIs. The server resolves these IDs locally and includes only each paper's title and available abstract as external evidence. A local repository comparison uses a fixed public commit and the four bounded RepoSim4Py views. OpenRouter and OpenAI retain the two-step summary and module comparison path, with cloud requests made only after the user selects a cloud provider. The dashboard caches results in browser storage.

## Local storage

`store.py` validates local input, uses SQLite transactions, migrates existing databases, and stores user-owned Kanban stages separately from public activity. The default seed is empty. The dashboard binds to `127.0.0.1` and disables address reuse on Windows so reopening the default launcher can reuse the existing dashboard.

The browser stores language, board grouping, guide completion and theme preference separately from the SQLite database. `ideaCollector.theme` accepts `system`, `light`, `dark` and `dimmed`. System resolves through `prefers-color-scheme`; explicit modes set `html[data-theme]` and update CSS custom properties without rebuilding records or maps. A storage failure leaves the theme switch usable for the current page.

## Conversation collection

Conversation collection has two separate paths.

1. A client task runs in Codex, Claude or Antigravity. It reads only the project conversation context already visible to that client, extracts zero to three user-raised ideas, removes private identifiers and passes an exact JSON array to `--import-conversations`. The collector creates a push-only source with an empty root. It never treats the client report as a directory authorization.
2. A user can explicitly authorize a local export folder in the Inbox. `ConversationScanner` reads supported native or JSON/JSONL records, filters non-user and automated turns, redacts secrets and local paths, hashes message identity and stores only redacted evidence. Cursors are per file and are reset when a file is replaced or rotated.

Both paths write to `conversation_candidates`, which is separate from `ideas`. Review actions are transactional. Accept creates a local-only idea, edit-and-save validates a new title and description, merge appends a bounded summary to an existing idea, ignore preserves the decision for future duplicate reports, and delete removes the candidate and evidence. The inbox count is exposed separately so the normal assistant-safe state can omit conversation titles and descriptions.

Client task prompts contain only a board fingerprint and fixed command shape. They do not contain transcript text, local paths or credentials. `--expect-board` fails closed when a task points at another SQLite file. A client task that cannot see the original conversation must report that limitation instead of claiming it scanned all windows. The approved-folder path is an explicit fallback.

`GET /api/state/assistant` returns categories, stages, public ideas, projects, papers, events and run status. It omits conversation-derived titles, all idea descriptions and queries, and replaces error details with boolean flags.

Accepted conversation ideas start with an empty query. Only `POST /api/sync` with an explicit `id` and public `query` starts a one-time GitHub and Crossref search for one of these ideas. Automatic search rotation keeps skipping them even after a user saves keywords. Existing public records still refresh by repository name or DOI.

