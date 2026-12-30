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

`model.py` is opt-in. It requires a key, forces the web search tool, requires a completed search, accepts only source URLs returned by that search, checks date freshness, and rejects duplicate titles. The key is sent only in the Authorization header and is never written to the database or report.

`store.py` validates all local input, uses SQLite transactions, migrates existing databases, and stores user-owned Kanban stages separately from public activity. The dashboard only binds to `127.0.0.1`.

