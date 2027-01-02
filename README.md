# Idea Auto Collector

**Languages:** English | [简体中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Español](README.es.md) | [Português](README.pt-BR.md) | [Русский](README.ru.md)


Idea Auto Collector finds public GitHub repositories and research papers related to your ideas. Use a local Kanban board to follow commits, releases and changes to Crossref records alongside your own research decisions.

[Homepage](https://vuiora.github.io/idea-auto-collector/) · [Watch the 45-second video](https://vuiora.github.io/idea-auto-collector/#video) · [Try the Kanban demo](https://vuiora.github.io/idea-auto-collector/demo/) · [Get started with GPT](#get-started-with-gpt) · [User guide](idea_collector/static/usage.html) · [Manual setup](#manual-setup) · [Follow related papers](#follow-related-papers) · [Screenshots](#screenshots) · [Deployment checks](docs/deployment-reliability.md)

![How Idea Auto Collector links GitHub projects and Crossref papers to a local board, compared with GitHub, Zotero, Meld and Kanboard.](docs/screenshots/feature-comparison.png)

[Read the comparison and sources](docs/feature-comparison.md)

*The [dashboard screenshots](#screenshots) and demo use fictional repositories, sample activity and simulated model responses. A new installation starts with an empty board.*

## From an idea to an evidence-backed decision

The collector is designed to answer five practical questions during technical research:

| Question | What the project provides | What you still decide |
| --- | --- | --- |
| **Has someone already implemented this?** | Search public GitHub repositories from an idea, keep the results linked to that idea, and inspect repository descriptions, README evidence, activity and releases. | Whether an implementation truly matches your requirements and license constraints. |
| **Which open-source projects are worth reusing?** | Rank candidates by search relevance and recency, optionally rerank them locally with RepoSim4Py, compare tracked repositories or a pinned reference commit, and show the closest modules. | Whether code quality, architecture, license, maintenance cost and integration effort are acceptable. |
| **Is this direction still maintained?** | Refresh public repository metadata, commits and releases; preserve activity history; and display project timelines. Archived status and stale activity are evidence to review. | How much maintenance risk you can tolerate. Recent activity is a signal, not a guarantee of future maintenance. |
| **Are there related papers or technical approaches?** | Search Crossref alongside GitHub, store DOI metadata, abstracts, publication dates, citation counts and structured reference DOIs, then refresh paper records and compare papers locally when possible. | Which research claims, methods and papers are relevant to your problem. Crossref metadata and citation counts are evidence, not a quality verdict. |
| **Should I continue, change direction or stop?** | Link ideas to projects and papers, preserve search history and evidence, compare alternatives, and move ideas through Kanban stages such as evaluation, research, validation and adoption. | Make the final decision from the collected evidence, your constraints and experiments. The collector does not make an automatic go/no-go decision. |

A typical workflow is:

1. Describe the idea and review the generated public search terms.
2. Search GitHub and Crossref together.
3. Inspect repository activity, releases, papers, DOI links and evidence history.
4. Compare tracked projects or papers with a project description, modules or a pinned public commit.
5. Record the decision in the local Kanban board and refresh the evidence as the direction changes.

The result is not an automatic recommendation. It is a local, evidence-backed workspace that makes the comparison visible and keeps the reasoning traceable.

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
Check the database path and dashboard URL. Match the PID and instance to /api/health. Verify HTTP 200 using HEAD /api/state and HEAD /prompts.md without reading saved ideas. If a check fails, report the failure. Otherwise give me the URL, database, PID, working directory and exact restart command.
Ask whether I want to capture an idea, review the board or schedule research. Wait for my answer before collecting or scheduling.
```

### Add an idea and find projects and papers

```text
Add an idea to this project's Idea Auto Collector and automatically
search GitHub for repositories and Crossref for papers. Guide me in English.

Idea description — Ask me to describe my idea first. Wait for my answer.
Idea title — Automatically summarize my description in a short title.
Research area — Ask me which area fits. If I'm unsure, infer it from my description.
Search keywords — Ask me which keywords to use. If I'm unsure, derive two
or three public English search terms from my description.

Keep any answers I've already given. Check GET /api/state/assistant
for duplicates, save the idea once and wait for both searches to finish.
Show the saved fields, repository links, recent activity and paper titles
with publication dates and DOI links. Report errors for each source.
Start by asking me what I would like to build, improve, or investigate.
```

For example, you might say “I want to group similar support tickets so we can spot recurring bugs. I'm not sure about the category or keywords.” The assistant could title it **Group support tickets by recurring bug**, choose **Technical research**, and search both sources for `support ticket clustering`.

### Manage the collection after setup

Choose **GPT prompts** on the dashboard or open the [English prompt library](idea_collector/static/prompts.md). Copy a prompt to research a topic, set up daily collection, refresh projects and papers, refine a search, move a card, review the board or retry a failed search. Copying a prompt only copies the instructions. You decide when to send them to your assistant.

Manual entry, GitHub and Crossref searches, and activity updates work without a model API key.

### Enable local RepoSim4Py ranking

The default engine adapts [RepoSim4Py](https://github.com/RepoMining/RepoSim4Py) for local comparisons. GitHub and Crossref find public candidates. The collector uses RepoSim4Py's UniXCoder-AdvTest encoder to rerank repository names and descriptions or paper titles and available abstracts against your search terms. This text ranking extends the original repository comparison method.

Run these commands from the checkout to install the optional dependencies and prepare the local encoder.

```powershell
python -m pip install -e ".[reposim-setup]"
python tools/setup_reposim.py
```

Setup downloads about 506 MB of pinned inputs, verifies their SHA-256 checksums and checks the exported ONNX model against PyTorch. For an offline export, pass `--source PATH` to the setup script with the pinned `config.json`, `tokenizer.json` and `model.safetensors` in that folder. The exact revisions and checksums are in [the setup script](tools/setup_reposim.py).

If you already have `roberta.onnx` and `tokenizer.json` in `data/reposim/encoder`, install just the runtime with `python -m pip install -e ".[reposim]"`. For a different location, set `IDEA_COLLECTOR_REPOSIM_ROOT` to the parent of `encoder` for both setup and the dashboard. Restart any running dashboard after upgrading. Without a working encoder, searches keep their usual order and add no new scores. The collector never switches to a cloud model automatically for comparisons.

For an existing board, run `python -m idea_collector --rank-existing` to fill missing scores using the saved search terms and public metadata. This step works offline, preserves prior scores and leaves the collection history and Kanban stages unchanged. Append `--db PATH` when using a separate database.

1. In **Projects** or **Papers**, select **关联分析 / Compare features** at the start of the toolbar. Choose **Find repositories and papers** to add an idea and search both sources. Each idea stores its own search scores.
2. To compare tracked records, enter your project description and modules and select **Start local comparison**. In Projects, you can instead select a tracked repository with a pinned commit as the reference. This compares it with every other tracked repository, even when the board is filtered.
3. Open a card to inspect the evidence and the three closest modules. **Search similarity** orders results by the idea's query. **Feature relevance** uses the latest comparison. Kanban sorting applies within each column. Cosines range from −1 to 1 and measure similarity. Check the evidence before deciding what to reuse.

## Manual setup

Requires Python 3.10 or newer. The base application has no third-party runtime dependencies.

```powershell
git clone https://github.com/Vuiora/idea-auto-collector.git
cd idea-auto-collector
python -m idea_collector --open
```

Open [http://127.0.0.1:8766/](http://127.0.0.1:8766/) if the browser does not open automatically. The service listens on loopback only.

The dashboard opens in English by default. Use the language selector in the header to choose English, 简体中文, 日本語, 한국어, Deutsch, Français, Español, Português or Русский. Your browser remembers the choice across the dashboard and user guide. Saved ideas, public records and model responses keep their original language. AI collection and cloud module comparisons use the selected output language while keeping category values and GitHub query terms compatible with existing data.

Use **Theme** in the header to choose **System**, **Light**, **Dark** or **Dimmed**. System follows the operating system preference. The selected mode is saved in the current browser and can be changed without reloading the board.

### Desktop tray package

The optional desktop package keeps the local dashboard running from a system-tray icon. Double-clicking the icon opens the Kanban dashboard in a native window. Closing the window returns to the tray while the local service keeps running. The tray menu also includes **在浏览器中打开** and **退出**.

Install the desktop runtime and start it from source:

```powershell
python -m pip install -e ".[desktop]"
idea-auto-collector-tray
```

Build a native package on the operating system where it will run:

```powershell
python -m pip install -e ".[packaging]"
python tools/build_packages.py --onefile --clean
```

The build produces two applications. `IdeaAutoCollector` starts the tray service. `IdeaAutoCollectorWindow` starts the Kanban window directly and owns its local service. On Linux, a graphical session and system tray implementation are required.

The desktop intro shows a weekly digest idea picking up four projects and two
papers before they land on a Kanban board. These examples stay out of your
database. Press `Esc` or click **Skip intro** to go straight to the workspace.
The window loads in parallel, with a timeout if the service is unavailable.
Reduced motion shows a static logo on supported desktops. Restoring an open
window from the tray skips the intro.

The light, dark and dimmed boards use mint for projects and lilac for papers.
Follow-up stages use gray for assessment, lake blue for research, lilac for
validation and teal for adoption.

On Windows, the window has rounded corners and a border that follows the
dashboard theme on Windows 11. A maximized window fills the available desktop.
The app uses a rounded mask when native corner styling is unavailable.

The output is written to `dist/IdeaAutoCollector-Windows/`, `dist/IdeaAutoCollector-macOS/` or `dist/IdeaAutoCollector-Linux/`. Windows produces an `.exe`. macOS and Linux produce native executables for their host systems. PyInstaller cannot create a macOS or Linux binary from Windows, so build each target on its own system or start the [desktop package workflow](.github/workflows/desktop.yml).

Tagged builds publish ready-to-download archives for Windows x64 and ARM64,
macOS x64 and ARM64, and Linux x64 and ARM64 in the
[GitHub Releases](https://github.com/Vuiora/idea-auto-collector/releases) page.
Each archive contains both `IdeaAutoCollector` (tray) and
`IdeaAutoCollectorWindow` (native window). The ARM64 targets are compiled on
native ARM64 GitHub-hosted runners. On Windows ARM64, the native window
uses the Microsoft Edge WebView2 Runtime. Keep both programs in the same
directory after extracting the archive.

Packaged applications keep the SQLite database in a per-user directory. Windows uses `%LOCALAPPDATA%\IdeaAutoCollector`, macOS uses `~/Library/Application Support/IdeaAutoCollector`, and Linux uses `$XDG_DATA_HOME/IdeaAutoCollector` or `~/.local/share/IdeaAutoCollector`. Set `IDEA_COLLECTOR_DATA_DIR` to choose another location.

### Quick setup and page guides

On the first launch, choose **Apply and start** to open the project board grouped by stage. You can also start with ideas grouped by source or the paper timeline. The same panel now includes **Connect notes and local ideas**. Use **Add an ideas folder and import** to choose an Obsidian, Logseq or Markdown folder, or **Import conversation ideas** to authorize a read-only conversation folder. **More tools** reveals advanced actions such as model collection, module comparison and deployment. Turn off **Collapse advanced tools** to keep them visible.

**Skip** or Esc keeps the current layout. Reopen **Quick setup** beside the page title to change the start page. The browser or desktop profile remembers your choice for this dashboard. Direct links still open their destination. Applying a layout does not start searches, scan folders, deploy projects or create sample records. The two local-source buttons open their setup forms only after you choose them.

Choose **Guide** for a walkthrough of the current view in Projects, Papers, Ideas or Inbox. Driver.js is bundled locally.

Select **User guide** beside the page title at any time for the full bilingual manual. It covers the four guided tabs, the `+ Add idea` entry, Agentero maps, local RepoSim4Py analysis and the optional documentation workflow.

The [OpenRouter setup guide](#optional-model-configuration) is optional. You can search GitHub and Crossref, refresh activity and manage Kanban cards without a model key.

New databases start with an empty Kanban board. Select **Add your first idea** to add an idea. The six categories cover product design, technical research, market research, user experience, growth, and other work. Switch to **By stage** to drag cards between stages. The timeline and table show public activity for the same projects.

In **Ideas → Board**, each card lists **Related projects** and **Related research** with totals. Select a repository name or paper title to open its details, then choose any of its **Related ideas** to follow the link back. Expand a group to see more than three matches, or select its heading to browse that idea’s matches in **Projects** or **Papers**. A shared record appears on every idea it belongs to.

The default database in a source checkout is `data/ideas.sqlite3`. Upgrading preserves existing records. To keep a separate collection, pass the same `--db` path to the dashboard and each scheduled command. On Windows, `start.cmd` opens the default dashboard and reuses it if it is already running.

GPT deployment uses `python -X utf8 -m idea_collector --ensure --port 8766`. It prints a verified JSON record and chooses another loopback port if needed. Read `database`, `url`, `pid`, `instance` and `restart` from that record.

## Track ideas from Obsidian, Logseq or Markdown

1. Add `#idea` to a note, for example `Send a weekly digest of GitHub releases. #idea`.
2. On your local dashboard, open **Ideas → Knowledge bases**. Choose an Obsidian vault, a file-based Logseq graph or a Markdown folder. Enter its absolute local path and choose **Connect and scan**.
3. Each new tagged note creates an idea by default. Change the tag or clear it to review all notes manually. Choose **Track** to create an idea or **Link existing** to attach a note without replacing an existing idea’s text. Duplicate titles always need review.
4. Switch to **By stage** and move a card. Sort by **Recent activity** to see updated ideas first. Open the idea to see the source note, stage changes and up to 50 recent events. **Copy Markdown** includes linked projects and papers for pasting back into your notes.

The dashboard checks enabled folders at startup and every five minutes while running. You can also sync, pause or disconnect a library. The reader recognizes inline tags, Obsidian `tags` and Logseq `tags::` properties. A unique `id` property keeps a note linked through moves and edits. Without one, the reader matches the same path or unique unchanged content. Removing a tag or file leaves the card and its stage intact. Disconnecting removes the note index, links and note events for that folder, keeping saved ideas.

The reader never writes to your notes. Titles and excerpts of up to 500 characters stay in local SQLite. Newly created note ideas are excluded from model discovery and automatic searches. Enter public terms in the idea details to search GitHub and Crossref once. Use local UTF-8 `.md` files under 2 MiB each. Hidden files and links are skipped. For large libraries, choose a subfolder within the scan limits of 128 MiB, 10,000 Markdown files and 50,000 directory entries. The static GitHub Pages demo has no access to local libraries.

## Choose public search terms

In **Add idea**, enter a description to get editable keywords from local rules. Once you edit the keywords, changes to the description leave your edits intact. Choose **Extract keywords** to replace them with fresh suggestions. If you clear the field yourself, **Save and search** uses the title. Check that the terms or title are safe to share before saving.

Start with plain words such as `time series forecasting`. For more control, try `"time series" +forecasting energy|weather -tutorial ?probabilistic`. This requires the exact phrase and `forecasting`, accepts either `energy` or `weather`, excludes `tutorial`, and favors `probabilistic` when present. You can add GitHub filters such as `language:Python stars:>50`.

Keep alternatives to four combinations or fewer. GitHub searches each combination. Crossref receives one search without GitHub filters. Exclusions and preferences stay local. You can group them with commas, as in `-tutorial,demo ?docs,examples`. A space without a comma starts a new term. The collector checks conditions against repository names and descriptions or paper titles and available abstracts. When installed, RepoSim4Py ranks eligible matches.

For a saved idea, **Extract keywords** only fills the field when you click it. Review the terms and select **Search again** to save and use them. New rules apply to future searches. Previously linked records and Kanban stages stay in place.

## Follow related papers

Each search can link up to three GitHub repositories and three Crossref works. Several ideas can share one paper and its follow-up stage.

1. Open an idea to see its related papers, or select **Papers** to browse the full collection. Search by title, author, venue or DOI. Open a card for the abstract when available, the DOI link and related ideas.
2. Choose **By stage** to move a card, **Table** to compare records or **Timeline** to review publication dates, Crossref metadata updates and changes in citation counts. A metadata update alone does not establish that the paper was revised. Citation changes use the date the collector observed them.
3. Choose **Refresh papers** in **Papers** to search Crossref and refresh tracked DOIs. **Refresh all** in **Projects** also updates GitHub. Both preserve earlier matches and stages. Check **Runs** for results from each source.

## Agentero project panorama

In **Projects**, choose **Agentero** next to **Table** or open `/#projects/agentero`. The map starts with the most-starred tracked repository matching your filters. Use the picker to switch projects, or open Agentero from a project’s details.

- **Forks**: the upstream repository, if available, and a sample of forks sorted by stars. The summary counts sampled forks with recent pushes, not how many have diverged from upstream.
- **References**: filter by direction to see who mentions the project (GitHub README search, plus code search with GitHub credentials) or which repositories its README links to. Search hits are not proof of a dependency.
- **Dependencies**: direct dependencies whose GitHub repositories can be identified from the project's software bill of materials (SBOM).
- **Same idea**: a dashed local link between tracked repositories matched to the same idea. It is never presented as GitHub evidence.

Select a node to inspect its metadata and source links. The graph samples up to 12 forks, 12 references in each direction and 12 dependency repositories. Hollow nodes have unknown star counts. The graph is fetched on demand and cached locally. If GitHub limits one source, the graph keeps the other sources and reports which source was unavailable. Use **Refresh graph** to bypass the cache.

## Agentero paper map

Choose **Agentero** next to **Table** or open `/#papers/agentero`. This local view adapts [Agentero](https://github.com/poco-ai/Agentero)'s graph algorithms. It works without installing the desktop app or configuring a model. It shows the first 120 papers in the current filter and sort order. Select a node to inspect its neighbors, open the full record or recenter the map. Drag to pan, drag nodes to reposition them, and use the wheel or zoom buttons to change scale.

**Similar papers** connects papers sharing reference DOIs or citing works in your library. The optional dashed links mean **Same idea**, not citation evidence. **Direct citations** uses arrows from citing to cited papers. Color indicates publication year; size reflects the Crossref citation count. For older records, use **Refresh papers** to collect reference DOIs where available. Opening the map itself does not contact Crossref.

Select **Explore references** on a paper with external references to see up to 12 of its out-of-library DOIs as hollow nodes. Select one to open its DOI or expand **Reference DOIs** on the original paper to see the full cached list. This does not add papers to the library.

## Screenshots

### From an idea to a project comparison

Suppose you want a weekly digest of new releases. Select **Add idea**, describe what you need and search for `github release digest`. Select **Compare features** to compare the tracked repositories with your project. Open a card to see which features overlap and what you would still need to build.

| Capture the idea | Review the project board |
| --- | --- |
| ![Form with a weekly release digest idea and public search terms](docs/screenshots/idea-form.png) | ![Project board grouping eight repositories by their last update, with relevance and follow-up stages on each card](docs/screenshots/project-board.png) |

### Track your decisions

In **Ideas**, choose **By stage**. Drag an idea from evaluation to research, validation or adoption. Updating a repository leaves your decision in place.

![Ideas grouped into four follow-up stages with a stage selector on each card](docs/screenshots/idea-stages.png)

### Compare activity over time

In **Projects**, choose **Timeline** to see when each project shipped a release. Select a commit or release marker to open its source on GitHub.

![Twelve months of project history with commit markers and labeled release versions](docs/screenshots/project-timeline.png)

## Interactive demo

[Try the sample board](https://vuiora.github.io/idea-auto-collector/demo/) or choose **Offline demo** on the [download page](https://vuiora.github.io/idea-auto-collector/#download) to download a single HTML file. Select **Get a weekly digest of GitHub releases**, save the example and view its three matches. Check whether Release radar supports weekly delivery, then move it to **Researching**.

In either demo, open **Theme** in the header to choose **System**, **Light**, **Dark** or **Dimmed**. On small screens, tap the icon next to **Add idea**. **Reset demo** clears your sample changes and keeps your theme.

The demo searches eight fictional projects in your browser. It uses sample activity and simulated comparisons. The installed app can search GitHub and Crossref and run optional model comparisons.

[![Watch the walkthrough showing three matches for a weekly release digest](docs/demo/launch-video-poster.png)](https://vuiora.github.io/idea-auto-collector/#video)

[Watch with subtitles](https://vuiora.github.io/idea-auto-collector/#video) · [MP4](docs/demo/idea-auto-collector-launch-v6-web.mp4) · [English subtitles](docs/demo/Idea-Auto-Collector.en.srt) · [中文字幕](docs/demo/Idea-Auto-Collector.zh-CN.srt)

| Project board | Feature comparison |
| --- | --- |
| ![Project board in the launch video](docs/demo/launch-video-board.png) | ![Feature comparison in the launch video](docs/demo/launch-video-compare.png) |

| Release timeline | Kanban stages |
| --- | --- |
| ![Release timeline in the launch video](docs/demo/launch-video-timeline.png) | ![Kanban stages in the launch video](docs/demo/launch-video-kanban.png) |

The [walkthrough notes](docs/demo/video-storyboard.md) include the transcript, chapter timings and downloads.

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
| POST | `/api/knowledge` | Local same-origin only. Use `list`, `connect`, `sync`, `pause`, `resume` or `disconnect` for folders, `track`, `link` or `unlink` for notes, and `{"action":"history","idea_id":1}` for activity. |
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


