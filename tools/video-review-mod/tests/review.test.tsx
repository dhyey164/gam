import { expect, test } from 'claude-code/testing'

// 1x1 PNG
const PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='
const PANE = {
  plugin: 'video-review',
  component: 'Pane',
  requestId: 'video-review',
  props: {
    title: 'Video review', isFocused: true, bodyColumns: 60, placement: 'dock',
    scroll: { offset: 0, bodyRows: 80 }, view: {},
  },
} as const

test('draw on a frame, add a note, send precise feedback', async ($, on) => {
  const runs: string[][] = []
  const sent: string[] = []
  on('command.register', () => ({ value: { command: 'video-review' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('process.run', (_, e) => {
    runs.push([...e.argv])
    const stdout = e.argv[0] === 'ffprobe'
      ? JSON.stringify({ streams: [{ width: 1080, height: 1920, r_frame_rate: '30/1', nb_read_packets: '878' }] })
      : ''
    return { value: { exitCode: 0, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }
  })
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ value: { base64: PNG } }))
  on('fs.write', () => ({ value: undefined }))
  on('prompt.submit', (_, e) => { sent.push(e.text); return { text: e.text } as never })

  await $.session.start({ cwd: '/proj', surface: 'desktop', isInteractive: true })
  const opened = await $.command.run({ command: 'video-review', args: 'out/igloo/v.mp4' } as never)
  expect(JSON.stringify(opened)).toContain('878 frames')

  const ui = await $.ui.mount({ ...PANE, surface: 'desktop' })
  expect(await ui.find({ type: 'Image' })).toBeDefined()
  expect(await ui.find({ type: 'Client' })).toBeDefined()

  await ui.press({ key: 'fwd1s' })
  await ui.select({ key: 'tool', value: 'arrow' })
  await ui.pointer({ type: 'down', x: 5, y: 5, button: 'left' })
  await ui.pointer({ type: 'move', x: 20, y: 30, button: 'left' })
  await ui.pointer({ type: 'up', x: 20, y: 30, button: 'left' })
  await ui.input({ key: 'note', text: 'Lift the lamp higher' })
  expect((await ui.find({ type: 'Text', text: /Notes \(1\)/ }))).toBeDefined()

  await ui.press({ key: 'send' })
  expect(sent).toHaveLength(1)
  expect(sent[0]).toContain('frame 30')
  expect(sent[0]).toContain('Lift the lamp higher')
  expect(sent[0]).toContain('red arrow')
  expect(runs.some(a => a[0] === 'python3')).toBe(true)
  await ui.unmount()
})

test('the terminal shows the frame and notes without the drawing layer', async ($, on) => {
  on('command.register', () => ({ value: { command: 'video-review' } }))
  on('ui.open', () => ({ value: { isPlaced: true } }))
  on('session.start', (_, e) => ({ cwd: e.cwd }))
  on('process.run', (_, e) => ({ value: { exitCode: 0, stdout: e.argv[0] === 'ffprobe'
    ? JSON.stringify({ streams: [{ width: 1080, height: 1920, r_frame_rate: '30/1', nb_read_packets: '90' }] }) : '',
    stderr: '', isStdoutTruncated: false, isStderrTruncated: false } }))
  on('fs.exists', () => ({ value: false }))
  on('fs.read', () => ({ value: { base64: PNG } }))
  await $.session.start({ cwd: '/proj', surface: 'terminal', isInteractive: true })
  await $.command.run({ command: 'video-review', args: '/abs/v.mp4' } as never)
  const ui = await $.ui.mount({ ...PANE, surface: 'terminal' })
  expect(await ui.find({ type: 'Client' })).toBeUndefined()
  expect(await ui.find({ type: 'Text', text: /desktop or mobile app/ })).toBeDefined()
  await ui.unmount()
})
