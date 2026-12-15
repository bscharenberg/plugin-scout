// Plugin Scout for Hermes Desktop and the Webapp (the browser version of Desktop).
//
// Plain ES module on the Desktop Plugin SDK: no build step, no bundled libraries, and only the three
// imports the loader allows. It reads the same backend as the old dashboard tab (dashboard/plugin_api.py,
// served at /api/plugins/plugin-scout). Colors come from the app's theme variables, so it follows every
// theme. All text is rendered as text, never as HTML. It recommends only: nothing here installs anything.
import { createElement as h, useEffect, useState } from 'react'
import { Badge, Button, ROUTES_AREA, SIDEBAR_NAV_AREA } from '@hermes/plugin-sdk'

const PATH = '/plugin-scout'

const ui = {
  page: { height: '100%', overflowY: 'auto', padding: '24px 28px', display: 'flex', flexDirection: 'column',
          gap: 18, maxWidth: 1100, fontSize: 13, color: 'var(--ui-text-primary)' },
  muted: { color: 'var(--ui-text-secondary)' },
  faint: { color: 'var(--ui-text-tertiary)', fontSize: 12 },
  panel: { border: '1px solid var(--ui-stroke-secondary)', borderRadius: 10, padding: 14 },
  title: { fontWeight: 600, fontSize: 14, marginBottom: 6, display: 'block' },
  label: { fontSize: 11, textTransform: 'uppercase', letterSpacing: '.04em', color: 'var(--ui-text-tertiary)' },
  row: { display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' },
  grid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 12 },
  code: { fontFamily: 'var(--ui-font-mono, ui-monospace, monospace)', fontSize: 12, padding: '2px 6px',
          borderRadius: 6, border: '1px solid var(--ui-stroke-secondary)', overflowWrap: 'anywhere' },
  pill: (on) => ({ padding: '5px 11px', borderRadius: 999, cursor: 'pointer', fontSize: 12,
                   border: '1px solid ' + (on ? 'var(--ui-accent)' : 'var(--ui-stroke-secondary)'),
                   color: on ? 'var(--ui-accent)' : 'var(--ui-text-secondary)', background: 'transparent' })
}

function plural (n, word) {
  return n + ' ' + word + (n === 1 ? '' : /(ch|sh|s|x)$/.test(word) ? 'es' : 's')
}
function plain (text) { return String(text || '').replace(/`/g, '') } // backticks are for the terminal
function sentence (parts) { return parts.map((r) => String(r).replace(/\.+$/, '')).join('. ') + '.' }

function Stat ({ label, value, hint }) {
  return h('div', { style: { ...ui.panel, padding: 12 } },
    h('div', { style: ui.label }, label),
    h('div', { style: { fontSize: 20, fontWeight: 600, margin: '2px 0' } }, value),
    h('div', { style: ui.faint }, hint))
}

function Jobs ({ jobs, selected, onSave }) {
  const [chosen, setChosen] = useState(selected || [])
  const [saving, setSaving] = useState(false)
  useEffect(() => { setChosen(selected || []) }, [JSON.stringify(selected || [])])
  const toggle = (n) => setChosen(chosen.includes(n) ? chosen.filter((x) => x !== n) : chosen.concat([n]))
  return h('div', { style: ui.panel },
    h('strong', { style: ui.title }, 'What should Hermes handle for you?'),
    h('p', { style: { ...ui.faint, marginBottom: 10 } },
      'Pick two to four. Picks follow what you choose and how you actually use Hermes.'),
    h('div', { style: ui.row }, jobs.map((job, i) => {
      const n = i + 1
      const on = chosen.includes(n)
      return h('button', { key: n, type: 'button', 'aria-pressed': on, style: ui.pill(on), onClick: () => toggle(n) }, job)
    })),
    h('div', { style: { marginTop: 12 } },
      h(Button, { disabled: saving, onClick: () => { setSaving(true); onSave(chosen).finally(() => setSaving(false)) } },
        saving ? 'Scouting...' : 'Update picks')))
}

function Pick ({ pick: p, onDismiss, copy }) {
  const [copied, setCopied] = useState(false)
  const strong = p.confidence === 'strong match'
  const reasons = (p.why ? [p.why] : []).concat(p.for_you || []).slice(0, 2)
  const tier = p.tier === 'official' || p.tier === 'verified' ? p.tier : 'community'
  return h('div', { style: { ...ui.panel, display: 'flex', flexDirection: 'column', gap: 8,
                             borderColor: strong ? 'var(--ui-accent)' : 'var(--ui-stroke-secondary)' } },
    h('div', { style: { ...ui.row, justifyContent: 'space-between' } },
      h('div', null,
        h('div', { style: { fontWeight: 600 } }, p.rank + '. ' + p.title),
        h('div', { style: ui.faint }, (p.interest ? 'For ' + p.interest + ' · ' : '') + tier)),
      h('div', { style: ui.row },
        h(Badge, { variant: strong ? 'success' : 'muted' }, strong ? 'Strong match' : 'Early guess'),
        tier !== 'community' ? h(Badge, { variant: 'outline' }, tier) : null)),
    p.what ? h('p', { style: ui.muted }, p.what) : null,
    reasons.length ? h('div', null, h('span', { style: ui.label }, 'Why it fits'), h('p', null, sentence(reasons))) : null,
    p.before_install ? h('details', { open: true },
      h('summary', { style: { ...ui.label, cursor: 'pointer' } }, 'Before you install'),
      h('p', { style: ui.muted }, p.before_install)) : null,
    p.heads_up ? h('p', { style: { color: 'var(--ui-warning, var(--ui-accent))' } }, 'Heads up: ' + p.heads_up) : null,
    h('div', { style: { ...ui.row, marginTop: 'auto' } },
      h('code', { style: ui.code }, p.install),
      h(Button, { size: 'xs', variant: 'outline', onClick: () => copy(p.install).then((ok) => {
        if (ok) { setCopied(true); setTimeout(() => setCopied(false), 1500) }
      }) }, copied ? 'Copied' : 'Copy'),
      h(Button, { size: 'xs', variant: 'ghost', onClick: () => onDismiss(p.name) }, 'Not for me')))
}

function Interests ({ topics, sources }) {
  return h('div', { style: ui.panel },
    h('strong', { style: ui.title }, 'Likely interests'),
    sources ? h('p', { style: { ...ui.faint, marginBottom: 8 } }, 'Read from ' + sources + '.') : null,
    topics.length
      ? topics.map((t) => h('div', { key: t.topic, style: { ...ui.row, padding: '4px 0' } },
          h('strong', null, t.topic),
          h(Badge, { variant: t.signal === 'strong signal' ? 'success' : 'muted' },
            t.signal === 'strong signal' ? 'Strong' : 'Guess'),
          h('span', { style: ui.faint }, t.why.join('; '))))
      : h('p', { style: ui.muted }, 'Nothing to go on yet. Choose above, or use Hermes for a few days.'))
}

function Finding ({ f }) {
  const danger = f.kind === 'conflict' || f.kind === 'pulled'
  return h('div', { style: { borderTop: '1px solid var(--ui-stroke-secondary)', paddingTop: 10, marginTop: 10 } },
    h('div', { style: ui.row },
      h(Badge, { variant: danger ? 'destructive' : 'warn' }, f.label), h('strong', null, plain(f.title))),
    f.meaning ? h('p', { style: { ...ui.muted, marginTop: 6 } }, f.meaning) : null,
    (f.about || []).length ? h('div', { style: { marginTop: 6 } },
      h('span', { style: ui.label }, 'What each plugin does'),
      f.about.map((a, j) => h('p', { key: j }, h('strong', null, a.title + ': '), plain(a.what)))) : null,
    (f.todo || []).length ? h('div', { style: { marginTop: 6 } },
      h('span', { style: ui.label }, 'What you can do'),
      h('ol', { style: { paddingLeft: 18, margin: '4px 0' } }, f.todo.map((step, j) => {
        const at = Math.max(step.lastIndexOf(': hermes '), step.lastIndexOf(': /scout'), step.lastIndexOf(': /memory'))
        return h('li', { key: j }, at > 0
          ? [step.slice(0, at + 1) + ' ', h('code', { key: 'c', style: ui.code }, step.slice(at + 2))]
          : plain(step))
      }))) : null,
    h('details', { style: { marginTop: 4 } },
      h('summary', { style: { ...ui.faint, cursor: 'pointer' } }, 'Why Scout flagged this'),
      f.evidence.map((e, j) => h('p', { key: j, style: ui.faint }, plain(e)))))
}

function Setup ({ findings, enabled }) {
  const serious = findings.filter((f) => f.severity >= 2)
  return h('div', { style: ui.panel },
    h('strong', { style: ui.title }, 'Your setup'),
    h('p', { style: ui.faint }, plural(enabled, 'other plugin') + ' enabled.'),
    serious.length
      ? serious.map((f, i) => h(Finding, { key: i, f }))
      : h('div', { style: { ...ui.row, marginTop: 8 } },
          h(Badge, { variant: 'success' }, findings.length ? 'Nothing serious' : 'All clear'),
          h('span', { style: ui.muted }, findings.length
            ? plural(findings.length, 'minor note') + '. Run /scout check in Hermes for details.'
            : enabled ? 'Nothing clashing, no settings problems.' : 'Nothing installed that could clash.')))
}

function ScoutPage ({ api }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const load = (promise) => {
    setBusy(true)
    return promise
      .then((d) => { setData(d); setError(d && d.error ? String(d.error) : null) })
      .catch((err) => setError(String((err && err.message) || err)))
      .finally(() => setBusy(false))
  }
  useEffect(() => { load(api.overview()) }, [])

  if (!data && !error) return h('div', { style: ui.page }, h('p', { style: ui.muted }, 'Scouting the catalog and your Hermes history...'))
  if (!data) {
    return h('div', { style: ui.page },
      h('p', null, 'Could not load Plugin Scout: ' + error),
      h('p', { style: ui.faint }, 'Its backend runs only when the plugin is enabled for this agent: hermes plugins enable plugin-scout'))
  }

  const strongCount = data.picks.filter((p) => p.confidence === 'strong match').length
  const serious = data.findings.filter((f) => f.severity >= 2).length
  return h('div', { style: ui.page },
    h('div', { style: { ...ui.row, justifyContent: 'space-between', alignItems: 'flex-start' } },
      h('div', { style: { maxWidth: 720 } },
        h('div', { style: ui.label }, 'Setup advisor'),
        h('h1', { style: { fontSize: 22, fontWeight: 600, margin: '2px 0 6px' } }, 'Plugin Scout'),
        h('p', { style: ui.muted },
          'Reads how you actually use Hermes and the whole plugin catalog, then shows what fits you, what each plugin ' +
          'does with your data, and whether your plugins and settings conflict. It runs on the computer Hermes runs on, ' +
          'and your conversations are never sent anywhere. It recommends only and never installs.')),
      h(Button, { variant: 'outline', disabled: busy, onClick: () => load(api.overview()) }, busy ? 'Scouting...' : 'Rescan')),
    h('div', { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 10 } },
      h(Stat, { label: 'Picks for you', value: String(data.picks.length), hint: plural(strongCount, 'strong match') }),
      h(Stat, { label: 'Catalog', value: (data.catalog_size || 0).toLocaleString(), hint: 'plugins read' }),
      h(Stat, { label: 'Your setup',
                value: serious ? plural(serious, 'item') : data.findings.length ? plural(data.findings.length, 'note') : 'All clear',
                hint: plural(data.enabled_plugins, 'plugin') + ' enabled' }),
      h(Stat, { label: 'Signals', value: String(data.sessions), hint: 'conversations read, last 30 days' }),
      h(Stat, { label: 'Privacy', value: 'Local', hint: 'your messages never leave' })),
    h(Jobs, { jobs: data.jobs, selected: data.selected_jobs, onSave: (jobs) => load(api.interests(jobs)) }),
    h('div', null,
      h('strong', { style: ui.title }, 'Plugins for you'),
      data.picks.length
        ? h('div', { style: ui.grid }, data.picks.map((p) =>
            h(Pick, { key: p.name, pick: p, copy: api.copy, onDismiss: (name) => load(api.dismiss(name)) })))
        : h('div', { style: { ...ui.panel, ...ui.muted } }, 'Nothing stands out yet. Choose what Hermes should handle above.')),
    h('div', { style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 12 } },
      h(Interests, { topics: data.topics, sources: data.sources }),
      h(Setup, { findings: data.findings, enabled: data.enabled_plugins })),
    error ? h('p', { style: ui.faint }, 'Note: ' + error) : null)
}

export default {
  id: 'plugin-scout',
  name: 'Plugin Scout',
  register (ctx) {
    const api = {
      overview: () => ctx.rest('/overview'),
      interests: (jobs) => ctx.rest('/interests', { method: 'POST', body: { jobs } }),
      dismiss: (name) => ctx.rest('/dismiss', { method: 'POST', body: { name } }),
      copy: (text) => ctx.os.writeClipboard(text).catch(() => false) // the command stays visible to copy by hand
    }
    ctx.registerMany([
      { id: 'page', area: ROUTES_AREA, data: { path: PATH }, render: () => h(ScoutPage, { api }) },
      { id: 'nav', area: SIDEBAR_NAV_AREA, data: { path: PATH, label: 'Plugin Scout', codicon: 'sparkle' } }
    ])
  }
}
