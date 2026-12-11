import type { ClientModule, ClientPointerEvent } from 'claude-code'

import type { Pt, Stroke, Tool } from '../types'

// The drawing layer laid over the frame: it turns pointer drags into strokes
// (points 0..1 across and down the frame) and draws every stroke as dots.
type Props = { strokes: Stroke[]; tool: Tool; color: string; cols: number; rows: number }
type Local = { drag: Stroke | null }

const STEP = 0.35 // cells between dots along a line

function along(a: Pt, b: Pt, cols: number, rows: number): Pt[] {
  const dx = (b[0] - a[0]) * cols
  const dy = (b[1] - a[1]) * rows
  const n = Math.max(1, Math.ceil(Math.hypot(dx, dy) / STEP))
  const out: Pt[] = []
  for (let i = 0; i <= n; i++) out.push([a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n])
  return out
}

/** The points to draw for one stroke, in frame units. */
export function dots(s: Stroke, cols: number, rows: number): Pt[] {
  const p = s.points
  if (p.length === 0) return []
  const a = p[0]!
  const b = p[p.length - 1]!
  if (s.tool === 'pen') {
    const out: Pt[] = [a]
    for (let i = 1; i < p.length; i++) out.push(...along(p[i - 1]!, p[i]!, cols, rows).slice(1))
    return out
  }
  if (s.tool === 'box') {
    const c: Pt[] = [a, [b[0], a[1]], b, [a[0], b[1]], a]
    return c.slice(1).flatMap((q, i) => along(c[i]!, q, cols, rows))
  }
  if (s.tool === 'circle') {
    const cx = (a[0] + b[0]) / 2
    const cy = (a[1] + b[1]) / 2
    const rx = Math.abs(b[0] - a[0]) / 2
    const ry = Math.abs(b[1] - a[1]) / 2
    const n = Math.max(12, Math.ceil((Math.PI * (rx * cols + ry * rows)) / STEP))
    const out: Pt[] = []
    for (let i = 0; i < n; i++) {
      const t = (i / n) * Math.PI * 2
      out.push([cx + rx * Math.cos(t), cy + ry * Math.sin(t)])
    }
    return out
  }
  // arrow: the shaft, then two barbs at the head
  const ang = Math.atan2((b[1] - a[1]) * rows, (b[0] - a[0]) * cols)
  const barb = (da: number): Pt => [b[0] + (2 * Math.cos(ang + da)) / cols, b[1] + (2 * Math.sin(ang + da)) / rows]
  return [...along(a, b, cols, rows), ...along(b, barb(2.6), cols, rows), ...along(b, barb(-2.6), cols, rows)]
}

const MAX_DOTS = 4000

const Sketch: ClientModule<Props, Local> = (props, surface) => {
  const { Box, Text } = surface.elements
  const { cols, rows } = props
  const local = surface.state ?? { drag: null }

  surface.onPointer((ev: ClientPointerEvent) => {
    if (ev.button && ev.button !== 'left') return
    const x = Math.min(1, Math.max(0, (ev.fine?.x ?? ev.x + 0.5) / cols))
    const y = Math.min(1, Math.max(0, (ev.fine?.y ?? ev.y + 0.5) / rows))
    const cur = surface.state?.drag ?? null
    if (ev.type === 'down') {
      surface.setState({ drag: { tool: props.tool, color: props.color, points: [[x, y]] } })
    } else if (ev.type === 'move' && cur && ev.button) {
      const last = cur.points[cur.points.length - 1]!
      if (Math.hypot((x - last[0]) * cols, (y - last[1]) * rows) < 0.3) return
      const points: Pt[] = cur.tool === 'pen' ? [...cur.points, [x, y]] : [cur.points[0]!, [x, y]]
      surface.setState({ drag: { ...cur, points } })
    } else if (ev.type === 'up' && cur) {
      const r = (n: number) => Math.round(n * 1000) / 1000
      const stroke: Stroke = { ...cur, points: cur.points.map(([px, py]) => [r(px), r(py)] as Pt) }
      // A click with no drag still marks a spot (as a small circle).
      if (stroke.points.length < 2) {
        const [px, py] = stroke.points[0]!
        stroke.tool = 'circle'
        stroke.points = [[r(px - 1.2 / cols), r(py - 1.2 / rows)], [r(px + 1.2 / cols), r(py + 1.2 / rows)]]
      }
      surface.post({ type: 'stroke', stroke })
      surface.setState({ drag: null })
    }
  })

  const all = local.drag ? [...props.strokes, local.drag] : props.strokes
  const marks: { x: number; y: number; color: string }[] = []
  for (const s of all) {
    for (const [px, py] of dots(s, cols, rows)) {
      if (marks.length < MAX_DOTS) marks.push({ x: px * cols, y: py * rows, color: s.color })
    }
  }

  return (
    <Box width={cols} height={rows}>
      {marks.map(m => (
        <Box position="absolute" left={m.x - 0.5} top={m.y - 0.5}>
          <Text color={m.color} bold>
            ●
          </Text>
        </Box>
      ))}
    </Box>
  )
}

export default Sketch
