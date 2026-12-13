import { expect, test } from 'claude-code/testing'

const PANE = {
  plugin: 'video-review', component: 'Pane', requestId: 'video-review',
  props: { title: 'Video review', isFocused: false, bodyColumns: 50, placement: 'dock', scroll: { offset: 0, bodyRows: 30 }, view: {} },
} as const

test('the pane links the review page and asks Claude to load the newest render', async ($, on) => {
  const sent: string[] = []
  on('command.register', () => ({ value: { command: 'video-review' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('fs.read', () => ({ value: JSON.stringify({ url: 'https://claude.ai/artifact/x' }) }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: 'out/igloo/a.mp4\n', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('prompt.submit', (_, e) => { sent.push(e.text); return { text: e.text } as never })
  await $.session.start({ cwd: '/proj', surface: 'desktop', isInteractive: true })
  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount({ ...PANE, surface })
    expect(await ui.find({ type: 'Link' })).toBeDefined()
    await ui.press({ key: 'newest' })
    await ui.unmount()
  }
  expect(sent[0]).toContain('out/igloo/a.mp4')
})

test('the pane asks Claude to load the newest styleframes as a stills set', async ($, on) => {
  const sent: string[] = []
  on('command.register', () => ({ value: { command: 'video-review' } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('fs.read', () => ({ value: JSON.stringify({ url: 'https://claude.ai/artifact/x' }) }))
  on('process.run', () => ({ value: { exitCode: 0, stdout: 'out/igloo/styleframes\n', stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('prompt.submit', (_, e) => { sent.push(e.text); return { text: e.text } as never })
  await $.session.start({ cwd: '/proj', surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  await ui.press({ key: 'stills' })
  await ui.unmount()
  expect(sent[0]).toContain('out/igloo/styleframes')
  expect(sent[0]).toContain('stills set')
})
