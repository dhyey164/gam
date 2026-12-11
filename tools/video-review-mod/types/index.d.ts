export type Tool = 'pen' | 'arrow' | 'circle' | 'box'
/** A point on the frame, 0..1 across and 0..1 down. */
export type Pt = [number, number]
export type Stroke = { tool: Tool; color: string; points: Pt[] }
export type Note = { id: string; frame: number; text: string; strokes: Stroke[] }
export type Review = {
  video: string
  fps: number
  frames: number
  width: number
  height: number
  frame: number
  tool: Tool
  color: string
  /** Strokes drawn on the current frame that no note holds yet. */
  strokes: Stroke[]
  notes: Note[]
  draft: string
  isPlaying: boolean
  status: string
}

declare module 'claude-code' {
  interface PluginState {
    'video-review': { review: Shaped<Review | null> }
  }
}
