# GPT prompts for Idea Auto Collector

Open your project in a coding assistant that can run local commands and access the dashboard on your computer. Paste one prompt as written. The assistant asks for missing details in the chat. You can answer “I'm not sure” for the research area, the search keywords, or both.

Each prompt works on its own. The dashboard's **GPT prompts** button copies the same instructions without including any of your saved ideas.

## Capture an idea

```text
Add an idea to this project's Idea Auto Collector and find related public GitHub repositories. Guide me through the entry in English. Skip questions I have already answered.

1. Idea description — Ask “What would you like to build, improve, or investigate?” Wait for my answer. Keep my meaning and fit the description within 500 characters.
2. Idea title — Summarize the description in a specific title of at most 60 characters. Generate it yourself.
3. Research area — Ask which area best fits my idea. Show the available categories in English. If I'm unsure, infer the closest category from my description.
4. Search keywords — Ask which public GitHub keywords to use. If I'm unsure, derive two or three English search terms from my description. Keep any keywords I supplied. Exclude private names and secrets.

Use GET /api/state to find the exact category values and check for duplicates. Submit title, detail, category and a nonempty query of at most 100 characters to POST /api/ideas once. Follow the returned run ID in /api/state until it finishes. Report the saved fields, which ones you inferred, and links to the matched repositories. If matching fails, keep the saved idea and explain the error.
```

## Deploy in this project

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

## Open the dashboard

```text
Open this project's Idea Auto Collector. Look in the project and its sibling <project-name>.idea-collector. If the database is missing or ambiguous, ask before proceeding. Never create a replacement database or stop another app.
From its checkout, use Python 3.10 or newer to run
python -X utf8 -m idea_collector --ensure --port 8766
Append --db with the existing database's quoted absolute path. Check the returned path, match the PID and instance to /api/health and verify /api/state and /prompts.md. On failure, report the error. On success, open the returned URL and report it with the idea and project counts.
```

## Research a topic

```text
Use this project's Idea Auto Collector for a one-time research session. Ask which problem or topic I want to investigate. If I'm unsure, suggest a topic from this project's public goals and let me choose.

Find up to three distinct ideas from primary sources published within the last 14 calendar days, including today. Verify dates and HTTPS links. Give each idea an English title, a practical test, a supported category and two or three public GitHub search terms. Compare against existing ideas locally. Keep private project text out of search queries.

Follow docs/daily-report.example.json and save a new UTF-8 JSON report. Use --import-report with the project's database. Report new ideas, source links, matches and errors. If no evidence qualifies, say so.
```

## Schedule daily research

```text
Set up daily research for this project's Idea Auto Collector. Ask what topics to follow, when to run and which time zone to use. If I'm unsure, suggest topics from the project and a local time. Confirm the schedule with me before enabling it.

Check for an existing job and reuse it. For a custom topic, schedule the research prompt in idea_collector/static/prompts.md with my chosen topic and verified project paths. For the collector's default topics, you can schedule python -m idea_collector --daily if a provider is configured and I agree to model charges. Keep keys out of chat and task definitions.

Use the dashboard's database and an available scheduler. Verify the enabled job and report the next run time. If scheduling is unavailable, tell me what remains. A dashboard schedule label alone does not run a job.
```

## Refresh tracked projects

```text
Refresh the public GitHub projects in this project's Idea Auto Collector. Use --sync with the dashboard's database. Preserve my ideas, follow-up stages and previous evidence. Compare the activity before and after the run. Report how many repositories refreshed, which gained new commits or releases, and any errors. Link to the new evidence.
```

## Refine an idea's search

```text
Ask which saved idea I want to search again. Resolve it against GET /api/state and clarify ambiguous matches. Ask for replacement GitHub keywords. If I'm unsure, derive two or three public English keywords from the saved description. Keep private details out of the query.

Send the existing numeric idea ID and the new query to POST /api/sync. Wait for the returned run to finish. Show the updated search terms, newly linked repositories and any errors. Keep previous matches and history.
```

## Move a Kanban card

```text
Ask which idea or repository I want to move and which follow-up stage it should enter. Read GET /api/state and show the stage choices in English. If I'm unsure, recommend a stage based on the evidence and wait for my choice.

Resolve the exact card and use POST /api/stage with the original stage value. Use a numeric ID for an idea or owner/repository for a project. Verify the change in /api/state and show the previous and current stages. Leave other cards unchanged.
```

## Review the board

```text
Review this project's Idea Auto Collector in English. Ask what period or research area to focus on. If I'm unsure, use the last seven days across all areas.

Read the saved data without changing it. Summarize new ideas, current Kanban stages and important public commits or releases. Separate the date an idea was saved from the date its source was published. Recommend up to three ideas to test next, with a reason, supporting links and a small first experiment for each. Flag any gaps in the evidence.
```

## Retry a failed search

```text
Check this project's Idea Auto Collector for failed runs. If more than one needs attention, ask which one to investigate. If I'm unsure, start with the most recent failure.

Identify the failed step. Retry a failed GitHub search with the existing idea ID. Reuse a verified saved report if its import failed. Preserve previous matches and avoid duplicate entries or repeat model charges. Verify the result and explain any unresolved issue without exposing keys.
```
