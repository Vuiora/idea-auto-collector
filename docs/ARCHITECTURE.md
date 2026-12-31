# Architecture

The collector keeps public evidence and user-managed follow-up stages in the same local SQLite database.

```text
form / report / model discovery ----> ideas <---- reviewed inbox candidates
                                        |
                          +-------------+-------------+
                          |                           |
                       matches                  paper_matches
                          |                           |
            GitHub -> projects + events    Crossref -> papers + paper_events
                          |                           |
                          +--------- local API -------+
                                        |
                       Kanban / timeline / table / paper map
```

## Runtime flow

`Radar.start` opens a run. `app.collect` searches GitHub and Crossref independently for up to three matches per source per idea. Saving a manual idea starts both searches for that idea. Report imports prioritize newly added ideas. Manual and daily model runs match each round's new ideas immediately, then rotate through pending searches and refresh repositories and DOIs known at the start of the run. Searches and updates commit independently. A failure in one source preserves earlier matches and the other source's results.

`--sync` and **Refresh all** run both sources without a model. **Papers → Refresh papers** sends `{"source":"papers"}` to `POST /api/sync` and skips GitHub. Adding an `id` retries one manual, imported or featured idea and skips the full refresh. `searched` and `error` track GitHub searches, while `paper_searched` and `paper_error` track Crossref.

`github.py` accepts public `owner/repository` names only. Search results are filtered for public, unarchived repositories. A result can contain a default-branch commit, an immutable URL, and a small set of dated history events. Refresh uses the latest commit and published release when available.

`literature.py` removes GitHub qualifiers from public topic terms and searches Crossref anonymously. It checks dates and title or abstract matches, deduplicates candidates, and refreshes tracked metadata by DOI. The adapter serializes Crossref requests. A normalized DOI identifies one `papers` row across many `paper_matches`. `paper_events` records publication, metadata deposits and observed citation-count changes separately. Partial publication dates retain their original precision. No full text is fetched.

The Agentero map loads `static/agentero.mjs` and `GET /api/paper-references` on demand. `paper_references` stores citing and cited DOIs separately from the board state. Targets outside the library can contribute to similarity without creating tracked papers. The browser averages normalized overlaps of reference lists and in-library citing works across available channels. Direct citation arrows come only from DOI evidence. Optional local idea links are dashed, never shown as direct citations.

The Projects Agentero view uses `POST /api/project-network` for one tracked repository at a time. `github.project_network` keeps forks, references and direct dependencies as separate directed edge types. Forks are sampled from GitHub's fork endpoint; references come from code/README search or outbound README links; dependencies are restricted to direct SBOM relationships whose package metadata identifies a GitHub repository. Missing sources are returned as errors rather than converted into inferred edges. SQLite snapshots in `project_networks` are reused for six hours without errors or ten minutes after a partial failure. The UI permits a dashed same-idea link only as local context.

The dashboard loads the local Driver.js stylesheet (`static/driver.css`) with the page and imports `static/driver.mjs` when the user selects **Guide**. `ideas.js` builds steps for the current page and view and skips missing targets. Replaying the guide never starts collection, model requests, conversation scans or deployments.

## Model requests

The optional OpenRouter guide submits a key to the loopback server via same-origin `POST /api/model-config`. The server checks its format and endpoint locally. `GET /api/model-config` returns only configuration flags. The browser can remember that the user skipped the guide. It never saves the key in browser storage.

Each `DashboardServer` keeps its own temporary key in memory. Manual collection and OpenRouter comparisons use the active key when a job starts. Clearing it or closing the server restores the previous configuration for future requests. Independent command-line jobs and child processes never inherit this temporary key.

`model.py` sends an optional Responses API request to the official OpenAI or OpenRouter endpoint selected by the key. A conflicting base URL stops the request. The key is sent only in the Authorization header. Model discovery uses public titles from the brief. All titles, including manual ones, participate in local duplicate detection. Both public searches use the query field, which defaults to the title for a manual idea.

Discovery requires evidence of a completed web search. An idea must cite a search result or an inline URL citation. On OpenRouter, GitHub links come from references to dated public commits and releases in the local brief. The adapter resolves those references locally and checks their dates. It accepts up to three distinct ideas dated within the last 14 calendar days. Related papers can predate this window. External JSON reports bypass the model, so the report author must verify their source links and publication dates before import.

**Compare features** calls `POST /api/module-comparisons` with a provider, project brief, module rules and up to ten tracked identifiers. A paper batch uses `kind` set to `paper` and a `papers` array of DOIs. The server resolves these IDs locally and includes only each paper's title and available abstract as external evidence. The first request summarizes each item and the user's project separately in one sentence each, up to 1,000 characters. The second compares the summaries and maps overlap to module names. The dashboard caches results in browser storage.

## Local storage

`store.py` validates local input, uses SQLite transactions, migrates existing databases, and stores user-owned Kanban stages separately from public activity. The default seed is empty. The dashboard binds to `127.0.0.1` and disables address reuse on Windows so reopening the default launcher can reuse the existing dashboard.

## Conversation collection

Conversation collection has two separate paths.

1. A client task runs in Codex, Claude or Antigravity. It reads only the project conversation context already visible to that client, extracts zero to three user-raised ideas, removes private identifiers and passes an exact JSON array to `--import-conversations`. The collector creates a push-only source with an empty root. It never treats the client report as a directory authorization.
2. A user can explicitly authorize a local export folder in the Inbox. `ConversationScanner` reads supported native or JSON/JSONL records, filters non-user and automated turns, redacts secrets and local paths, hashes message identity and stores only redacted evidence. Cursors are per file and are reset when a file is replaced or rotated.

Both paths write to `conversation_candidates`, which is separate from `ideas`. Review actions are transactional. Accept creates a local-only idea, edit-and-save validates a new title and description, merge appends a bounded summary to an existing idea, ignore preserves the decision for future duplicate reports, and delete removes the candidate and evidence. The inbox count is exposed separately so the normal assistant-safe state can omit conversation titles and descriptions.

Client task prompts contain only a board fingerprint and fixed command shape. They do not contain transcript text, local paths or credentials. `--expect-board` fails closed when a task points at another SQLite file. A client task that cannot see the original conversation must report that limitation instead of claiming it scanned all windows. The approved-folder path is an explicit fallback.

`GET /api/state/assistant` returns categories, stages, public ideas, projects, papers, events and run status. It omits conversation-derived titles, all idea descriptions and queries, and replaces error details with boolean flags.

Accepted conversation ideas start with an empty query. Only `POST /api/sync` with an explicit `id` and public `query` starts a one-time GitHub and Crossref search for one of these ideas. Automatic search rotation keeps skipping them even after a user saves keywords. Existing public records still refresh by repository name or DOI.

