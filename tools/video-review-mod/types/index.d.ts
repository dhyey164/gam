export type Loaded = { video: string; at: number }

declare module 'claude-code' {
  interface PluginState {
    'video-review': { loaded: Shaped<Loaded | null> }
  }
}
