import { atom, read, update } from 'claude-code'
import type { EngineInterface as Surface, Register } from 'claude-code'

// The review itself runs in the "Video review" page (a real video player with
// drawing). This mod is the bridge: it opens that page and asks Claude to load
// a video into it.
const PANE = 'video-review'
const CONFIG = 'tools/video-review/reviewer.json'
const loaded = atom({ plugin: 'video-review', key: 'loaded' } as const, null, { shape: 'loaded-1' })

let cwd = '.'

async function reviewerUrl($: Surface): Promise<string | undefined> {
  try {
    const cfg = JSON.parse(await $.fs.read(`${cwd}/${CONFIG}`)) as { url?: unknown }
    return typeof cfg.url === 'string' && cfg.url.startsWith('https://') ? cfg.url : undefined
  } catch {
    return undefined
  }
}

async function newestVideo($: Surface): Promise<string | undefined> {
  const r = await $.process.run(['bash', '-lc', 'ls -t out/*/*.mp4 2>/dev/null | head -1'], { cwd })
  return r.stdout.trim() || undefined
}

async function askLoad($: Surface, video: string) {
  await update($, loaded, () => ({ video, at: Date.now() }))
  await $.prompt.submit({
    text: `Load \`${video}\` into the Video review page (publish it as the page's video.mp4 with its review.json) so I can review it.`,
    asUser: true,
  })
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    cwd = e.cwd
    await $.command.register({
      name: 'video-review',
      description: 'Open the video review page; with a path, load that video into it first',
      argumentHint: '[video.mp4]',
    })
    return next(e)
  })

  on('command.run', { command: 'video-review' }, async ($, e) => {
    try {
      await $.ui.open({ id: PANE, title: 'Video review' })
      const path = e.args.trim()
      if (path) {
        await askLoad($, path)
        return { text: `Asked Claude to load ${path} into the review page.` }
      }
      const url = await reviewerUrl($)
      return { text: url ? `Video review page: ${url}` : 'No review page yet: ask Claude to make one.' }
    } catch (err) {
      return { text: `Video review failed: ${String(err).slice(0, 300)}` }
    }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Link } = $.ui.resolve(e)
    const url = await reviewerUrl($)
    const last = await read($, loaded)
    return (
      <Box flexDirection="column" gap={1}>
        <Text>
          Review videos in the <Text bold>Video review</Text> page: real playback, frame stepping, drawing on the frame,
          notes on the timeline, and a Send to Claude button.
        </Text>
        {url ? <Link href={url}>Open the Video review page</Link> : <Text dimColor>No review page yet.</Text>}
        <Box flexDirection="row" gap={1}>
          <Button key="newest" variant="primary" label="Load newest render"
            onPress={async () => {
              const v = await newestVideo($)
              if (v) await askLoad($, v)
              else $.ui.toast('No video found under out/.')
            }} />
        </Box>
        {last && <Text dimColor>Last asked to load: {last.video}</Text>}
        <Text dimColor>Or type /video-review out/&lt;project&gt;/&lt;file&gt;.mp4</Text>
      </Box>
    )
  })
}
