// Smoke test for desktop/plugin.js, run in CI with Node (no packages): node tests/desktop_smoke.mjs
// Swaps the two imports for tiny stubs, registers the plugin, then renders the whole page with sample data
// so a typo, a missing import or a bad field read fails here instead of in someone's Desktop.
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import assert from 'node:assert/strict'

const here = new URL('.', import.meta.url).pathname
const dir = mkdtempSync(join(tmpdir(), 'scout-desktop-'))
const source = readFileSync(join(here, '..', 'desktop', 'plugin.js'), 'utf8')
const imports = source.match(/^import .*$/gm)
assert.deepEqual(imports.map((l) => l.split(' from ')[1]), ["'react'", "'@hermes/plugin-sdk'"], 'only the allowed imports')
writeFileSync(join(dir, 'plugin.mjs'), source.replace("from 'react'", "from './react.mjs'")
  .replace("from '@hermes/plugin-sdk'", "from './sdk.mjs'"))
writeFileSync(join(dir, 'react.mjs'), `
export const createElement = (type, props, ...children) => ({ type, props: props || {}, children })
export const useState = (v) => [globalThis.__state.length ? globalThis.__state.shift() : v, () => {}]
export const useEffect = () => {}`)
writeFileSync(join(dir, 'sdk.mjs'), `
export const Badge = (p) => ({ type: 'badge', props: p, children: [] })
export const Button = (p) => ({ type: 'button', props: p, children: [] })
export const ROUTES_AREA = 'routes'
export const SIDEBAR_NAV_AREA = 'sidebar.nav'`)

const plugin = (await import(join(dir, 'plugin.mjs'))).default
assert.equal(plugin.id, 'plugin-scout')
const regs = []
const calls = []
plugin.register({
  rest: async (path, opts) => { calls.push([path, opts]); return {} },
  os: { writeClipboard: async () => true },
  registerMany: (cs) => regs.push(...cs)
})
assert.deepEqual(regs.map((r) => r.area), ['routes', 'sidebar.nav'])

const data = {
  picks: [
    { rank: 1, name: 'google-meet', title: 'Google Meet', tier: 'official', confidence: 'strong match', interest: 'calendar',
      what: 'Joins a call.', for_you: ['Calendar came up in 3 of your 10 chats'], before_install: 'Sends audio to Google.',
      heads_up: 'Needs a setting.', install: 'hermes plugins install google-meet' },
    { rank: 2, name: 'pilot', title: 'Pilot', tier: 'community', confidence: 'early guess', install: 'hermes plugins install pilot' }],
  topics: [{ topic: 'calendar', signal: 'strong signal', why: ['came up in 3 of 10 chats'] }],
  sources: 'your chats', sessions: 10, enabled_plugins: 3, jobs: ['Research', 'Coding'], selected_jobs: [2],
  interests: [], catalog_size: 2917,
  findings: [
    { kind: 'likely', label: 'Caution', title: 'A and B both step in on `terminal`', severity: 2, meaning: 'Both rewrite commands.',
      todo: ['If you only need A, turn B off: hermes plugins disable b', 'Test them together'],
      about: [{ title: 'A', what: 'Guards commands.' }], evidence: ['Both wrap each tool call.'] },
    { kind: 'update', label: 'Update', title: 'u', severity: 1, evidence: [], todo: [] }]
}

const texts = []
function walk (node, state) {
  if (node == null || node === false) return
  if (Array.isArray(node)) return node.forEach((n) => walk(n))
  if (typeof node !== 'object') { texts.push(String(node)); return }
  if (typeof node.type === 'function') {
    globalThis.__state = state || []
    return walk(node.type({ ...node.props, children: node.children }))
  }
  walk(node.children)
  if (node.props && node.props.children) walk(node.props.children)
}
const page = regs.find((r) => r.area === 'routes').render()
walk(page, [data])                                    // the loaded page
const text = texts.join(' | ')
for (const want of ['Plugin Scout', 'Google Meet', 'hermes plugins install google-meet', 'Strong match',
  'Your setup', 'hermes plugins disable b', '2,917']) assert.ok(text.includes(want), 'page shows ' + want)
assert.ok(!text.includes('`'), 'backticks are stripped')

texts.length = 0
walk(regs.find((r) => r.area === 'routes').render(), [null, 'offline'])   // the error page
assert.ok(texts.join(' ').includes('hermes plugins enable plugin-scout'))

console.log('desktop page ok:', regs.length, 'contributions,', text.length, 'characters rendered')
