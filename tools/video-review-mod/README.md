# video-review

A Claude Code mod for giving precise feedback on a rendered video.

`/video-review [path.mp4]` opens a pane with the video (the newest `out/*/*.mp4` if no path is given).

- Scrub with the buttons or hotkeys: `[` / `]` one second, `,` / `.` one frame, `p` play/pause.
- Draw on the paused frame (desktop and mobile app): pen, arrow, circle or box, in five colours. `u` undoes, `c` clears.
- Type what should change and press **Add note**. Notes are listed by timestamp; click one to jump back to it.
- **Send feedback to Claude** writes full-resolution annotated frames and `feedback.md` to
  `<video folder>/review/<timestamp>/` and submits a message listing each note with its time, frame number,
  your text and a description of every mark (tool, colour, position in % of the frame).

Needs `ffmpeg`, `ffprobe` and `python3` with Pillow on the machine Claude Code runs on.
