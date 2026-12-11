import { atom, read, update } from 'claude-code'
import type { EngineInterface as Surface, Register, Timer } from 'claude-code'

import type { Note, Pt, Review, Stroke, Tool } from '../types'

const PANE = 'video-review'
const review = atom({ plugin: 'video-review', key: 'review' } as const, null, { shape: 'review-1' })

const COLORS = [
  { value: '#ff3b3b', label: 'Red' },
  { value: '#ffd400', label: 'Yellow' },
  { value: '#2ee6ff', label: 'Cyan' },
  { value: '#3dff6e', label: 'Green' },
  { value: '#ffffff', label: 'White' },
] as const
const TOOLS: { value: Tool; label: string }[] = [
  { value: 'pen', label: 'Pen' },
  { value: 'arrow', label: 'Arrow' },
  { value: 'circle', label: 'Circle' },
  { value: 'box', label: 'Box' },
]
const PREVIEW_W = 432 // pixels across of the frames shown in the pane
const PLAY_STEP = 6 // frames advanced per playback tick
const CELL_ASPECT = 0.5 // a cell's width over its height

const clock = (f: number, fps: number) => {
  const s = f / fps
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${(s % 60).toFixed(1).padStart(4, '0')}`
}
const colorName = (c: string) => COLORS.find(k => k.value === c)?.label.toLowerCase() ?? c

/** Where on the frame a set of points sits, in words a reviewer would use. */
function where(points: Pt[]): string {
  const xs = points.map(p => p[0])
  const ys = points.map(p => p[1])
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  const cx = (x0 + x1) / 2
  const cy = (y0 + y1) / 2
  const h = cx < 0.33 ? 'left' : cx > 0.67 ? 'right' : 'centre'
  const v = cy < 0.33 ? 'top' : cy > 0.67 ? 'bottom' : 'middle'
  const pct = (n: number) => `${Math.round(n * 100)}%`
  return `${v}-${h} (x ${pct(x0)}–${pct(x1)}, y ${pct(y0)}–${pct(y1)})`
}

function describe(s: Stroke): string {
  const c = colorName(s.color)
  const a = s.points[0]!
  const b = s.points[s.points.length - 1]!
  const pct = (p: Pt) => `(${Math.round(p[0] * 100)}%, ${Math.round(p[1] * 100)}%)`
  if (s.tool === 'arrow') return `${c} arrow from ${pct(a)} pointing to ${pct(b)}, ${where([b])}`
  if (s.tool === 'circle') return `${c} circle around ${where([a, b])}`
  if (s.tool === 'box') return `${c} box around ${where([a, b])}`
  return `${c} pen mark over ${where(s.points)}`
}

function isStroke(v: unknown): v is Stroke {
  const s = v as Stroke
  return (
    typeof s === 'object' && s !== null &&
    TOOLS.some(t => t.value === s.tool) &&
    typeof s.color === 'string' && /^#[0-9a-f]{6}$/i.test(s.color) &&
    Array.isArray(s.points) && s.points.length > 0 && s.points.length < 5000 &&
    s.points.every(p => Array.isArray(p) && p.length === 2 && p.every(n => typeof n === 'number' && n >= -0.1 && n <= 1.1))
  )
}

let cwd = '.'
let cacheDir = ''
let player: Timer | undefined
const frames = new Map<number, string>() // frame -> PNG base64

function abs(p: string) {
  return p.startsWith('/') ? p : `${cwd}/${p}`
}

async function newestVideo($: Surface): Promise<string | undefined> {
  const r = await $.process.run(['bash', '-lc', 'ls -t out/*/*.mp4 2>/dev/null | head -1'], { cwd })
  return r.stdout.trim() || undefined
}

async function load($: Surface, path: string): Promise<string> {
  const video = abs(path)
  const probe = await $.process.run([
    'ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets',
    '-show_entries', 'stream=width,height,r_frame_rate,nb_read_packets', '-of', 'json', video,
  ])
  if (probe.exitCode !== 0) return `Could not open ${path}: ${probe.stderr.trim().slice(0, 300)}`
  const st = JSON.parse(probe.stdout).streams?.[0]
  if (!st) return `${path} has no video stream.`
  const [n, d] = String(st.r_frame_rate).split('/').map(Number)
  const fps = d ? (n ?? 30) / d : (n ?? 30)
  frames.clear()
  cacheDir = `/tmp/video-review/${Date.now()}`
  await $.process.run(['mkdir', '-p', cacheDir])
  await update($, review, () => ({
    video, fps, frames: Number(st.nb_read_packets), width: st.width, height: st.height,
    frame: 0, tool: 'circle' as Tool, color: '#ff3b3b', strokes: [], notes: [], draft: '',
    isPlaying: false, status: '',
  }))
  // Playback frames, every PLAY_STEP-th one, extracted in one pass in the background.
  void $.process.run(
    ['ffmpeg', '-v', 'error', '-i', video, '-vf', `select=not(mod(n\\,${PLAY_STEP})),scale=${PREVIEW_W}:-2`,
      '-fps_mode', 'passthrough', `${cacheDir}/p%05d.png`],
    { timeoutMs: 300000 },
  ).catch(() => undefined)
  return `Reviewing ${path}: ${st.width}×${st.height}, ${Number(st.nb_read_packets)} frames at ${fps} fps.`
}

async function frameImage($: Surface, r: Review, f: number): Promise<string | undefined> {
  const hit = frames.get(f)
  if (hit) return hit
  let file = `${cacheDir}/p${String(f / PLAY_STEP + 1).padStart(5, '0')}.png`
  if (f % PLAY_STEP !== 0 || !(await $.fs.exists(file).catch(() => false))) {
    file = `${cacheDir}/f${f}.png`
    const run = await $.process.run(['ffmpeg', '-v', 'error', '-y', '-ss', String(f / r.fps), '-i', r.video,
      '-frames:v', '1', '-vf', `scale=${PREVIEW_W}:-2`, file])
    if (run.exitCode !== 0) return undefined
  }
  const bytes = await $.fs.read(file, { as: 'bytes' })
  if (frames.size > 400) frames.delete(frames.keys().next().value as number)
  frames.set(f, bytes.base64)
  return bytes.base64
}

function seek($: Surface, f: number) {
  return update($, review, r => (r ? { ...r, frame: Math.max(0, Math.min(r.frames - 1, Math.round(f))) } : r))
}

function stopPlay() {
  player?.cancel()
  player = undefined
}

async function togglePlay($: Surface) {
  const r = await read($, review)
  if (!r) return
  if (player) {
    stopPlay()
    await update($, review, x => (x ? { ...x, isPlaying: false } : x))
    return
  }
  await update($, review, x => (x ? { ...x, isPlaying: true, frame: x.frame - (x.frame % PLAY_STEP) } : x))
  player = $.clock.every((1000 * PLAY_STEP) / r.fps, () => {
    void update($, review, x => {
      if (!x) return x
      const next = x.frame + PLAY_STEP
      if (next >= x.frames) {
        stopPlay()
        return { ...x, isPlaying: false }
      }
      return { ...x, frame: next }
    })
  })
}

async function addNote($: Surface, text: string) {
  await update($, review, r => {
    if (!r || (!text.trim() && r.strokes.length === 0)) return r
    const note: Note = { id: `n${Date.now()}`, frame: r.frame, text: text.trim(), strokes: r.strokes }
    const notes = [...r.notes, note].sort((a, b) => a.frame - b.frame)
    return { ...r, notes, strokes: [], draft: '' }
  })
}

async function send($: Surface) {
  stopPlay()
  let r = await read($, review)
  if (!r) return
  // A note typed or drawn but not added yet goes too.
  if (r.draft.trim() || r.strokes.length) {
    await addNote($, r.draft)
    r = (await read($, review))!
  }
  if (r.notes.length === 0) {
    $.ui.toast('Add a note or draw on a frame first.')
    return
  }
  await update($, review, x => (x ? { ...x, isPlaying: false, status: 'Preparing annotated frames…' } : x))
  const stamp = new Date().toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15)
  const dir = `${r.video.replace(/\/[^/]+$/, '')}/review/${stamp}`
  await $.process.run(['mkdir', '-p', dir])
  const lines: string[] = [
    `Video review of \`${r.video.replace(`${cwd}/`, '')}\` (${r.notes.length} note${r.notes.length > 1 ? 's' : ''}).`,
    `Annotated frames are full-resolution PNGs; positions are % of frame width/height from the top-left.`,
    '',
  ]
  for (const [i, n] of r.notes.entries()) {
    const tag = `${String(i + 1).padStart(2, '0')}_f${n.frame}`
    let image = ''
    if (n.strokes.length) {
      const raw = `${dir}/${tag}_raw.png`
      const out = `${dir}/${tag}.png`
      const spec = `${dir}/${tag}.json`
      await $.process.run(['ffmpeg', '-v', 'error', '-y', '-ss', String(n.frame / r.fps), '-i', r.video, '-frames:v', '1', raw])
      await $.fs.write(spec, JSON.stringify(n.strokes))
      const py = await $.process.run(['python3', `${$.plugin.root}/scripts/annotate.py`, raw, out, spec])
      image = py.exitCode === 0 ? out : raw
      await $.process.run(['rm', '-f', spec, ...(py.exitCode === 0 ? [raw] : [])])
    } else {
      image = `${dir}/${tag}.png`
      await $.process.run(['ffmpeg', '-v', 'error', '-y', '-ss', String(n.frame / r.fps), '-i', r.video, '-frames:v', '1', image])
    }
    lines.push(`${i + 1}. **${clock(n.frame, r.fps)} · frame ${n.frame}**: ${n.text || '(no text, see drawing)'}`)
    for (const s of n.strokes) lines.push(`   - ${describe(s)}`)
    lines.push(`   - frame: \`${image.replace(`${cwd}/`, '')}\``)
  }
  lines.push('', 'Please look at each annotated frame, apply these corrections, and log them in CLAUDE.md.')
  const text = lines.join('\n')
  await $.fs.write(`${dir}/feedback.md`, text + '\n')
  await update($, review, x => (x ? { ...x, notes: [], strokes: [], draft: '', status: `Sent ${r!.notes.length} notes · ${dir.replace(`${cwd}/`, '')}` } : x))
  await $.prompt.submit({ text, asUser: true })
}


export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    cwd = e.cwd
    await $.command.register({
      name: 'video-review',
      description: 'Review a video: scrub, draw on frames, add notes, send feedback to Claude',
      argumentHint: '[video.mp4]',
    })
    return next(e)
  })

  on('command.run', { command: 'video-review' }, async ($, e) => {
    try {
    const path = e.args.trim() || (await newestVideo($))
    if (!path) return { text: 'No video found. Pass a path: /video-review out/<proj>/<video>.mp4' }
    const msg = await load($, path)
    await $.ui.open({ id: PANE, title: 'Video review' })
    return { text: msg }
    } catch (err) {
      return { text: `Video review failed to open: ${String(err).slice(0, 300)}` }
    }
  })

  on('ui.message', { element: 'sketch' }, async ($, e) => {
    const d = e.data as { type?: string; stroke?: unknown }
    if (d?.type !== 'stroke' || !isStroke(d.stroke)) return {}
    const stroke = d.stroke
    stopPlay()
    await update($, review, r => (r ? { ...r, isPlaying: false, strokes: [...r.strokes, stroke].slice(-60) } : r))
    return {}
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button, Input, Select, Image, Client } = $.ui.resolve(e) as any
    const r = await read($, review)
    if (!r) return <Text dimColor>Run /video-review [video.mp4] to load a video.</Text>

    // Size the frame to the pane, keeping the video's shape.
    const ratio = (r.height / r.width) * CELL_ASPECT
    let cols = Math.min(Math.max(16, e.props.bodyColumns - 2), 72)
    let rows = Math.round(cols * ratio)
    const maxRows = Math.max(16, (e.props.scroll?.bodyRows ?? 48) - 12)
    if (rows > maxRows) {
      rows = maxRows
      cols = Math.round(rows / ratio)
    }
    cols = Math.min(cols, 255)
    rows = Math.min(rows, 255)

    const png = await frameImage($, r, r.frame)
    const here = r.notes.filter(n => n.frame === r.frame)
    const shown = [...here.flatMap(n => n.strokes), ...r.strokes]
    const canDraw = Boolean(Client) && e.surface !== 'terminal'

    return (
      <Box flexDirection="column">
        <Text>
          <Text bold>{r.video.split('/').pop()}</Text>
          <Text dimColor>  {clock(r.frame, r.fps)} / {clock(r.frames, r.fps)} · frame {r.frame}/{r.frames - 1}</Text>
        </Text>
        <Box flexDirection="row" flexWrap="wrap">
          <Button key="back1s" label="◀◀ 1s" hotkey="[" onPress={() => seek($, r.frame - r.fps)} />
          <Button key="back1f" label="◀ 1f" hotkey="," onPress={() => seek($, r.frame - 1)} />
          <Button key="play" label={r.isPlaying ? '⏸ Pause' : '▶ Play'} hotkey="p" variant="primary" onPress={() => togglePlay($)} />
          <Button key="fwd1f" label="1f ▶" hotkey="." onPress={() => seek($, r.frame + 1)} />
          <Button key="fwd1s" label="1s ▶▶" hotkey="]" onPress={() => seek($, r.frame + r.fps)} />
        </Box>
        <Box flexDirection="row" flexWrap="wrap">
          <Select key="tool" label="Tool" value={r.tool} options={TOOLS}
            onSelect={(v: string) => update($, review, x => (x ? { ...x, tool: v as Tool } : x))} />
          <Select key="color" label="Colour" value={r.color} options={COLORS}
            onSelect={(v: string) => update($, review, x => (x ? { ...x, color: v } : x))} />
          <Button key="undo" label="Undo" hotkey="u"
            onPress={() => update($, review, x => (x ? { ...x, strokes: x.strokes.slice(0, -1) } : x))} />
          <Button key="clear" label="Clear" hotkey="c"
            onPress={() => update($, review, x => (x ? { ...x, strokes: [] } : x))} />
        </Box>
        <Box position="relative" width={cols} height={rows}>
          {png
            ? <Image key="frame" source={{ png }} columns={cols} rows={rows} alt={`frame ${r.frame}`} />
            : <Text dimColor>Loading frame {r.frame}…</Text>}
          {canDraw && (
            <Box position="absolute" top={0} left={0} width={cols} height={rows}>
              <Client key="sketch" module="./sketch.tsx" width={cols} height={rows}
                props={{ strokes: shown, tool: r.tool, color: r.color, cols, rows }} />
            </Box>
          )}
        </Box>
        {!canDraw && <Text dimColor>Drawing works in the desktop or mobile app; here you can still add notes.</Text>}
        <Input key="note" rows={2} value={r.draft} placeholder="What should change on this frame?"
          submitLabel="Add note"
          onInput={(v: string) => update($, review, x => (x ? { ...x, draft: v } : x))}
          onSubmit={(v: string) => addNote($, v)} />
        <Box flexDirection="column" marginTop={1}>
          <Text bold>Notes ({r.notes.length})</Text>
          {r.notes.length === 0 && <Text dimColor>Pause on a frame, draw on it, type what to change, then Add note.</Text>}
          {r.notes.map((n, i) => (
            <Box flexDirection="row">
              <Button key={`go-${n.id}`} plain onPress={() => seek($, n.frame)}>
                {`${i + 1}. ${clock(n.frame, r.fps)} f${n.frame}`}
              </Button>
              <Text> {n.text || '(drawing)'} </Text>
              <Text dimColor>{n.strokes.length ? `✎${n.strokes.length} ` : ''}</Text>
              <Button key={`del-${n.id}`} label="✕" dimColor
                onPress={() => update($, review, x => (x ? { ...x, notes: x.notes.filter(k => k.id !== n.id) } : x))} />
            </Box>
          ))}
        </Box>
        <Box marginTop={1}>
          <Button key="send" label="Send feedback to Claude" variant="primary" onPress={() => send($)} />
        </Box>
        {r.status !== '' && <Text dimColor>{r.status}</Text>}
      </Box>
    )
  })
}
