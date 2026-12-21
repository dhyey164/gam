# Video review loop

Page: **Video review**, artifact slug `ae4b01b9-30de-4834-8613-e54e1c72c11c`
(https://claude.ai/artifact/NXJVihf5gY3FihSyWG57K1), private to the owner. Source in `tools/video-review/`,
launcher mod in `tools/video-review-mod/` (`/video-review`). Needs the claude-artifacts tools; a local session must
have that connector, otherwise hand the files to the owner.

## Load something
- **Video:** copy to `tools/video-review/video.mp4`, write `review.json` (`name`, `fps`, `frames`), then
  `publish_files` index.html + video.mp4 + review.json (base_version = live version from `get_artifact`).
- **Styleframes:** `tools/video-review/stills/NNNN.jpg` (fixed: `NNNN_v2.jpg`, Cycles: `NNNN_cy.jpg`), `review.json`
  `"mode":"stills","stills":{"name","items":[{"file","frame","label"}]}` keeping name/fps/frames.
  For H1: `python tools/h1_compose_stills.py [--src DIR --suffix S --name N]` writes both.
- Tell the owner you **updated** the artifact (never "published": they read it as shared).

## When a note arrives ("Send to Claude" comment naming a review id)
1. `db_get reviews/<id>`: notes (frame, text, strokes 0..1, optional `start`/`end` range, `refs` asset ids →
   `read_asset`). Stills reviews: `kind:"stills"`, `stills[]` with `verdict`.
2. Annotate full-res frames with `tools/video-review-mod/scripts/annotate.py` and look at each (range: first, middle,
   last). The pin may sit on a different still than the problem (rmxvtv347 was pinned on 940, the paper is at 700).
3. Every note → a C-row / Art-direction line in CLAUDE.md tagged with the review id + a qa.py check proven
   FAIL-before / pass-after. Send the new rules to ScriptWriter.
4. Fix only what's marked; re-render only changed stills ("dont re render all ... just update the changes only").
5. `reply_comment` in the thread listing which rule/check each note became, **and** `db_write replies/<id>` =
   `{review, video, at (ISO), text}` with the same plain text. Resolve only quick finished fixes.
6. In chat, one short line: what was done, reply is in the thread.
