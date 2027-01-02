window.__ModuleLoader__.load({
  id: '@bshubit/dsh-marker-scan',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useCallback, useEffect, useMemo, useState } = React

    const TAB_ID = '@bshubit/dsh-marker-scan/markers'
    const KIND = 'bshubit.markers'
    const ROUTE = '/api/bshubit/marker-scan'
    const TAGS = ['TODO', 'FIXME', 'HACK', 'XXX', 'NOTE', 'BUG', 'OPTIMIZE']

    const en = {
      title: 'Code markers',
      description: 'Scan the project for TODO/FIXME/HACK/XXX/NOTE/BUG',
      scan: 'Scan', scanning: 'Scanning...', tags: 'Tags', include: 'Path contains',
      exclude: 'Exclude paths', count: 'markers', files: 'files', empty: 'No markers matched',
      error: 'Scan failed', open: 'Open at line', truncated: 'Results truncated',
    }
    const zh = {
      title: '代码标记', description: '扫描项目中的 TODO/FIXME/HACK/XXX/NOTE/BUG',
      scan: '扫描', scanning: '扫描中…', tags: '标签', include: '路径包含',
      exclude: '排除路径', count: '个标记', files: '个文件', empty: '没有匹配的标记',
      error: '扫描失败', open: '打开到行', truncated: '结果已截断',
    }
    const locales = { en, zh, ja: en, es: en, fr: en, de: en, ru: en, pt: en }

    const CSS = `
.ms-page { height:100%; min-height:0; display:flex; flex-direction:column; color:var(--dsw-alias-label-primary); background:var(--dsw-alias-bg-base); font-family:system-ui,-apple-system,"Segoe UI",sans-serif; }
.ms-page * { box-sizing:border-box; }
.ms-head { flex:0 0 auto; display:flex; align-items:center; gap:8px; flex-wrap:wrap; padding:8px 12px; border-bottom:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); }
.ms-title { font-size:12px; font-weight:600; }
.ms-count { font-size:11px; color:var(--dsw-alias-label-secondary); }
.ms-actions { display:inline-flex; gap:6px; margin-left:auto; }
.ms-btn { height:26px; padding:0 10px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font-size:12px; font-family:inherit; cursor:pointer; white-space:nowrap; }
.ms-btn:hover:not(:disabled) { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, var(--dsw-alias-bg-layer-2)); border-color:var(--dsw-alias-brand-primary); }
.ms-btn.primary { background:var(--dsw-alias-brand-primary); border-color:var(--dsw-alias-brand-primary); color:var(--dsw-alias-bg-base); font-weight:600; }
.ms-btn:disabled { opacity:.55; cursor:default; }
.ms-filters { flex:0 0 auto; display:flex; align-items:center; gap:8px; flex-wrap:wrap; padding:7px 12px; border-bottom:1px solid var(--dsw-alias-border-l1); }
.ms-tag { height:22px; padding:0 7px; border:1px solid var(--dsw-alias-border-l2); border-radius:999px; background:transparent; color:var(--dsw-alias-label-secondary); font:600 10.5px/1 ui-monospace,SFMono-Regular,Consolas,monospace; cursor:pointer; }
.ms-tag.active { border-color:var(--dsw-alias-brand-primary); color:var(--dsw-alias-brand-primary); background:color-mix(in srgb, var(--dsw-alias-brand-primary) 12%, transparent); }
.ms-input { height:26px; padding:0 8px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font-size:11.5px; font-family:inherit; }
.ms-input::placeholder { color:var(--dsw-alias-label-secondary); }
.ms-input.include { flex:1 1 150px; min-width:120px; }
.ms-input.exclude { flex:1 1 150px; min-width:120px; }
.ms-list { flex:1 1 auto; min-height:0; overflow:auto; padding:4px 8px; }
.ms-row { display:flex; align-items:flex-start; gap:7px; width:100%; padding:4px 6px; border:0; border-radius:5px; background:transparent; color:var(--dsw-alias-label-primary); text-align:left; cursor:pointer; font:11.5px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; }
.ms-row:hover { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, transparent); }
.ms-loc { flex:0 0 auto; color:var(--dsw-alias-label-secondary); }
.ms-badge { flex:0 0 auto; min-width:56px; padding:0 4px; border-radius:4px; background:color-mix(in srgb, var(--dsw-alias-state-warn-primary) 18%, transparent); color:var(--dsw-alias-state-warn-primary); font-size:10px; font-weight:700; text-align:center; }
.ms-badge.FIXME, .ms-badge.BUG { background:color-mix(in srgb, var(--dsw-alias-state-error-primary) 18%, transparent); color:var(--dsw-alias-state-error-primary); }
.ms-badge.NOTE { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 16%, transparent); color:var(--dsw-alias-brand-primary); }
.ms-text { flex:1 1 auto; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.ms-author { flex:0 0 auto; color:var(--dsw-alias-label-secondary); font-size:10.5px; }
.ms-empty { padding:16px 12px; color:var(--dsw-alias-label-secondary); font-size:12px; }
.ms-error { padding:8px 12px; border-top:1px solid var(--dsw-alias-border-l1); color:var(--dsw-alias-state-error-primary); font-size:12px; white-space:pre-wrap; }
.ms-note { padding:4px 12px 6px; color:var(--dsw-alias-state-warn-primary); font-size:11px; }
@media (max-width: 560px) { .ms-input.exclude { display:none; } }
`

    function messageOf(error) {
      return error instanceof Error ? error.message : String(error)
    }

    function makeMarkersPage(t) {
      return function MarkersPage(props) {
        const { sessionId, openMarker } = props
        const [active, setActive] = useState(() => Object.fromEntries(TAGS.map((tag) => [tag, true])))
        const [include, setInclude] = useState('')
        const [exclude, setExclude] = useState('')
        const [scanning, setScanning] = useState(false)
        const [scan, setScan] = useState(null)
        const [error, setError] = useState(null)

        const selectedTags = useMemo(() => TAGS.filter((tag) => active[tag]), [active])

        const runScan = useCallback(async () => {
          setScanning(true)
          setError(null)
          try {
            const response = await fetch(ROUTE, {
              method: 'POST',
              headers: { 'content-type': 'application/json' },
              body: JSON.stringify({ action: 'scan', sessionId, tags: selectedTags, include, exclude, max_results: 500 }),
            })
            const payload = await response.json().catch(() => ({}))
            if (!response.ok) throw new Error(payload?.error || ('HTTP ' + String(response.status)))
            setScan(payload)
          } catch (caught) {
            setError(messageOf(caught))
          } finally {
            setScanning(false)
          }
        }, [sessionId, selectedTags, include, exclude])

        useEffect(() => { void runScan() }, [])

        const toggle = (tag) => setActive(current => ({ ...current, [tag]: !current[tag] }))
        const markers = Array.isArray(scan?.markers) ? scan.markers : []
        const open = (marker) => {
          if (typeof openMarker === 'function') openMarker(marker.path, marker.line)
        }

        return h('div', { className: 'ms-page' }, [
          h('style', { key: 'style' }, CSS),
          h('div', { key: 'head', className: 'ms-head' }, [
            h('span', { key: 'title', className: 'ms-title' }, t('title')),
            h('span', { key: 'count', className: 'ms-count' },
              scan ? `${scan.total} ${t('count')} · ${scan.files_scanned} ${t('files')}` : ''),
            h('div', { key: 'actions', className: 'ms-actions' }, [
              h('button', {
                key: 'scan', type: 'button', className: 'ms-btn primary',
                disabled: scanning || selectedTags.length === 0, onClick: () => { void runScan() },
              }, scanning ? t('scanning') : t('scan')),
            ]),
          ]),
          h('div', { key: 'filters', className: 'ms-filters' }, [
            TAGS.map((tag) => h('button', {
              key: tag, type: 'button',
              className: 'ms-tag' + (active[tag] ? ' active' : ''),
              'data-ms-tag': tag, onClick: () => toggle(tag),
            }, tag)),
            h('input', {
              key: 'include', className: 'ms-input include', value: include,
              placeholder: t('include'), onInput: (event) => setInclude(event.target.value),
            }),
            h('input', {
              key: 'exclude', className: 'ms-input exclude', value: exclude,
              placeholder: t('exclude'), onInput: (event) => setExclude(event.target.value),
            }),
          ]),
          h('div', { key: 'list', className: 'ms-list' },
            markers.length === 0
              ? h('div', { className: 'ms-empty' }, scanning ? t('scanning') : t('empty'))
              : markers.map((marker) => h('button', {
                key: marker.path + ':' + marker.line + ':' + marker.column,
                type: 'button', className: 'ms-row', title: marker.snippet + (sessionId ? '' : ''),
                onClick: () => open(marker),
              }, [
                h('span', { key: 'loc', className: 'ms-loc' }, marker.path + ':' + marker.line),
                h('span', { key: 'badge', className: 'ms-badge ' + marker.tag }, marker.tag),
                h('span', { key: 'text', className: 'ms-text' }, marker.text || marker.snippet),
                marker.author ? h('span', { key: 'author', className: 'ms-author' }, marker.author) : null,
              ]))),
          scan?.truncated ? h('div', { key: 'note', className: 'ms-note' }, t('truncated')) : null,
          error ? h('div', { key: 'error', className: 'ms-error', role: 'alert' }, t('error') + ': ' + error) : null,
        ])
      }
    }

    return {
      inject: ['slots', 'locale'],
      apply(ctx) {
        ctx.effect(() => ctx.locale.register('markerScan', locales), 'bshubit-marker-scan: dictionaries')
        const t = ctx.locale.bind('markerScan')
        const Page = makeMarkersPage(t)

        if (typeof ctx.inject === 'function') {
          ctx.inject(['sidebarRightTabs'], (child) => {
            try {
              child.effect(() => child.sidebarRightTabs.register({
                id: TAB_ID,
                kind: KIND,
                title: () => t('title'),
                guide: [{
                  id: 'marker-scan', order: 30,
                  title: () => t('title'),
                  description: () => t('description'),
                }],
              }), 'bshubit-marker-scan: tab')
            } catch { /* duplicate registration is non-fatal on reload */ }
          })

          ctx.effect(() => ctx.slots.inject('sidebar.right.pane.tab', () => ctx.slots.register({
            name: 'sidebar.right.pane.tab',
            key: TAB_ID,
            inject: (sessionId) => ({
              sessionId,
              openMarker: (markerPath, line) => {
                if (!sessionId) return
                const encoded = String(markerPath).split('/').map(encodeURIComponent).join('/')
                try {
                  ctx.sidebarRight?.openResource?.(`dsh-resource://file/session/${sessionId}/${encoded}`, { params: { line } })
                } catch { /* the sidebar may not be mounted */ }
              },
            }),
          }, Page)), 'bshubit-marker-scan: body')

          ctx.inject(['shortcuts'], (child) => {
            const profiles = ['web:windows', 'desktop:windows', 'web:linux', 'desktop:linux', 'web:macos', 'desktop:macos']
            const defaults = Object.fromEntries(profiles.map((profile) => [profile, { code: 'KeyK', modifiers: ['primary', 'alt'] }]))
            try {
              child.effect(() => child.shortcuts.register({
                id: 'bshubit.marker-scan.open',
                label: () => t('title'),
                aliases: ['markers', 'todo'],
                defaults,
                regions: ['page'],
                modals: [],
                resolve: () => ({
                  status: 'handled',
                  run: () => { try { ctx.sidebarRight?.openTab?.(KIND) } catch { /* optional */ } },
                }),
              }), 'bshubit-marker-scan: shortcut')
            } catch { /* a conflicting binding must not break the plugin */ }
          })
        }
      },
      __test: { TAGS },
    }
  },
})
