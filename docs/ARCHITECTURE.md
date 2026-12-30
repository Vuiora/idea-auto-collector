# Architecture

The collector keeps a deliberately narrow boundary between evidence collection and project management.

```text
form / daily report
        |
        v
  validation + SQLite ----> ideas <----> projects <---- events
        |                      |              |
        +---- local API -------+--------------+
                         |
                         v
                    Kanban / timeline / table
```

## Runtime flow

`app.collect` claims a run, imports optional model suggestions, searches each pending idea, then refreshes known projects in parallel. Each successful project response is committed independently. A failed search is attached to its idea and remains visible for retry.

`github.py` accepts public `owner/repository` names only. Search results are filtered for public, unarchived repositories. A result can contain a default-branch commit, an immutable URL, and a small set of dated history events. Refresh uses the latest commit and published release when available.

`model.py` sends an optional Responses API request to the official OpenAI or OpenRouter endpoint selected by the key. A conflicting base URL stops the request. The key is sent only in the Authorization header. Model discovery uses public titles from the brief. All titles, including manual ones, participate in local duplicate detection. GitHub search uses the query field, which falls back to the idea title.

Both model paths require evidence of a completed web search. An idea must cite a search result or an inline URL citation. On OpenRouter, GitHub links instead come from references to dated public commits and releases in the local brief. The adapter resolves those references locally and checks their dates. It accepts up to three distinct ideas dated within the last 14 calendar days. External JSON reports bypass the model, so the report author must verify their source links and publication dates before import.

`store.py` validates local input, uses SQLite transactions, migrates existing databases, and stores user-owned Kanban stages separately from public activity. The default seed is empty. The dashboard binds to `127.0.0.1` and disables address reuse on Windows so reopening the default launcher can reuse the existing dashboard.

