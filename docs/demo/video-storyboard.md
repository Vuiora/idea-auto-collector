# Idea Auto Collector · V6 launch storyboard

Watch how a search for a weekly release digest leads to three projects and one question to investigate. The 45-second video has English narration and selectable English and Simplified Chinese subtitles. Both exports are 1920×1080 at 30 fps.

## Watch and try

- [Watch the walkthrough](https://vuiora.github.io/idea-auto-collector/)
- [Try the sample board](https://vuiora.github.io/idea-auto-collector/demo/) or [open the single-file version](./Idea-Auto-Collector-Demo.html)
- [Download the web MP4](./idea-auto-collector-launch-v6-web.mp4)
- [Download the master MP4](./idea-auto-collector-launch-v6-master.mp4)
- [Download English SRT subtitles](./Idea-Auto-Collector.en.srt)
- [Download English WebVTT subtitles](./Idea-Auto-Collector.en.vtt)
- [Download Simplified Chinese SRT subtitles](./Idea-Auto-Collector.zh-CN.srt)
- [Download Simplified Chinese WebVTT subtitles](./Idea-Auto-Collector.zh-CN.vtt)
- [View the video poster](./launch-video-poster.png)

## Data and production notes

The browser walkthrough is a self-contained sample. The eight repositories, their activity, the release history, the feature comparison and the AI result shown in the video are fictional or simulated. The video keeps this visible with `Demo · Fictional data`, and the comparison panel is labeled `Optional AI / Simulated analysis`.

The installed app can search GitHub and Crossref. You can enable AI comparisons with OpenRouter or OpenAI. The initial storyboard used Astra 6.3 through OpenRouter (`openai/gpt-6.3-astra`, reasoning effort `low`). The comparison screen shows the same settings.

The `launch-video` and `remotion-best-practices` skills guided the edit. A single product window follows the cursor from the form to the matching cards, comparison, release timeline and Kanban board.

After editing the browser demo, run `python tools/pack_demo.py` from the repository root to rebuild the offline HTML. Use `python tools/pack_demo.py --check` to verify it without writing files.

## Final storyboard

| Time | Screen action | Story |
|---|---|---|
| 00:00–00:04.2 | A cursor clicks **Star** on the fictional `papertrail-labs/release-radar` repository. | What made you star this project? |
| 00:04.2–00:06.1 | The repository card expands into the project board under **Start with an idea**. | Keep the reason you wanted to follow a project. |
| 00:06.1–00:12.1 | Click **Add idea**. Enter `Weekly release digest` and `github release digest`, then click **Save and search**. | Save a concrete idea and its search terms. |
| 00:12.1–00:15.4 | The board shows **Release radar**, **Traceview** and **Pulse mail**. | The idea becomes a small set of projects to follow. |
| 00:15.4–00:24.6 | Open **Compare features**. The modal compares Idea Auto Collector with **Release radar**, shows **Strong match / Activity tracking**, and asks whether the digest can be sent weekly. | Compare each project's main function and keep the unresolved question visible. |
| 00:24.6–00:33.5 | Switch to **Timeline** and click the **Dec 18** release marker. Hold on `v1.12.0 · Release digest`. | Check commits and releases to see what actually shipped. The release confirms the digest feature, while weekly delivery remains unconfirmed. |
| 00:33.5–00:39.8 | Return to **Board**, choose **By stage**, and drag **Release radar** into **Researching**. | Turn the open question into the next follow-up step. |
| 00:39.8–00:45.0 | The logo appears, followed by `github.com/Vuiora/idea-auto-collector`. | Invite viewers to try the free, open-source app locally. |

## Word-for-word English transcript

| Time | Voice-over |
|---|---|
| 00:00.50–00:04.22 | Ever star a GitHub project and forget why? |
| 00:04.86–00:07.00 | Start with the idea instead. |
| 00:07.78–00:11.14 | I want a weekly digest of GitHub releases. |
| 00:12.16–00:15.42 | Idea Auto Collector finds three related projects. |
| 00:16.22–00:19.36 | Compare what each one actually does. |
| 00:20.46–00:21.83 | It groups releases, |
| 00:21.90–00:23.56 | but can it send them weekly? |
| 00:25.00–00:27.54 | Check the commits and releases. |
| 00:28.50–00:30.80 | Version one point twelve adds a digest. |
| 00:30.90–00:33.08 | The schedule is still an open question. |
| 00:34.10–00:36.10 | Drag it into Researching |
| 00:36.74–00:38.84 | so you know what to check next. |
| 00:40.20–00:42.44 | Try Idea Auto Collector on GitHub. |
| 00:42.82–00:44.32 | It’s free and open source. |

The transcript above matches the English SRT after joining each cue's wrapped lines. The final 0.68 seconds is an end-card hold after the last spoken line.

## Frame references

| Moment | Reference |
|---|---|
| Matching projects on the board | [Project board frame](./launch-video-board.png) |
| Main-function comparison | [Feature comparison frame](./launch-video-compare.png) |
| Commit and release history | [Release timeline frame](./launch-video-timeline.png) |
| Follow-up stage change | [Kanban frame](./launch-video-kanban.png) |
