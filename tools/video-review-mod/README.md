# video-review

Opens the **Video review** page (a claude.ai artifact, see `tools/video-review/`) from Claude Code.

- `/video-review` opens a pane with a link to the page and a **Load newest render** button.
- `/video-review out/<project>/<file>.mp4` asks Claude to load that video into the page.

In the page: play, scrub, step frame by frame, draw (pen, arrow, circle, box) on a paused frame, pin notes to
exact frames, then **Send to Claude**. The notes and drawings are saved in the page's database and Claude is
woken with a summary; it renders annotated full-resolution frames from the source video and applies the fixes.
