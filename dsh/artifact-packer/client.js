window.__ModuleLoader__.load({
  id: '@bshubit/dsh-artifact-packer',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useCallback, useState } = React

    const TAB_ID = '@bshubit/dsh-artifact-packer/viewer'
    const KIND = 'bshubit.artifact-packer'
    const ROUTE = '/api/bshubit/artifact-packer'

    const en = {
      title: 'Artifact packer (ZIP / SFX)',
      description: 'Package workspace artifacts as ZIP archives or self-extracting executables, with a sidebar panel and model tools.',
      source: 'Source directory', output: 'Output file', format: 'Format', zip: 'ZIP archive', sfx: 'Self-extracting executable',
      entry: 'Entry executable', entryHint: 'Required for SFX, e.g. hello.exe (max 27 bytes)',
      note: 'Description', noteHint: 'Optional SFX trailer description (max 63 bytes)',
      exclude: 'Extra excludes', excludeHint: 'Comma-separated file/dir names',
      overwrite: 'Overwrite existing output', pack: 'Pack', packing: 'Packing…', inspect: 'Inspect output', inspecting: 'Inspecting…',
      emptyHint: 'Enter a workspace-relative directory, choose ZIP or SFX, then pack. The model can also call artifact_pack / artifact_info.',
      result: 'Package result', details: 'Package contents', sourceDefault: 'workspace-relative path, e.g. dist/site',
      outputDefault: 'optional; defaults to a sibling file', size: 'Size', bytes: 'bytes', entries: 'Entries',
      sha: 'SHA-256', copy: 'Copy', copied: 'Copied', copyFailed: 'Copy failed', error: 'Packing failed',
      entryValue: 'Entry', descriptionValue: 'Description', sfxInfo: 'SFX trailer', noResult: 'No package yet',
      method: 'Method', stored: 'store', deflated: 'deflate', truncated: 'Showing a subset of entries',
      path: 'Path', formatValue: 'Format', payload: 'Payload', crc: 'CRC32', version: 'Version',
    }
    const zh = {
      title: '产物打包器（ZIP / 自解压）',
      description: '将工作区产物打成 ZIP 压缩包或自解压可执行文件，提供侧边栏面板和模型工具。',
      source: '源目录', output: '输出文件', format: '格式', zip: 'ZIP 压缩包', sfx: '自解压可执行文件',
      entry: '入口程序', entryHint: 'SFX 必填，例如 hello.exe（最多 27 字节）',
      note: '描述', noteHint: '可选，写入 SFX 尾部（最多 63 字节）',
      exclude: '额外排除', excludeHint: '逗号分隔的文件/目录名',
      overwrite: '覆盖已有输出', pack: '打包', packing: '打包中…', inspect: '查看产物', inspecting: '读取中…',
      emptyHint: '输入工作区内的源目录，选择 ZIP 或自解压，然后点击打包。模型也可以调用 artifact_pack / artifact_info。',
      result: '打包结果', details: '包内容', sourceDefault: '工作区相对路径，例如 dist/site',
      outputDefault: '可选；默认输出到源目录同级', size: '大小', bytes: '字节', entries: '条目',
      sha: 'SHA-256', copy: '复制', copied: '已复制', copyFailed: '复制失败', error: '打包失败',
      entryValue: '入口', descriptionValue: '描述', sfxInfo: 'SFX 尾部信息', noResult: '暂无产物',
      method: '方式', stored: 'store', deflated: 'deflate', truncated: '仅显示部分条目',
      path: '路径', formatValue: '格式', payload: '载荷', crc: 'CRC32', version: '版本',
    }
    const locales = { en, zh, ja: en, es: en, fr: en, de: en, ru: en, pt: en }

    const CSS = `
.ap-page { height:100%; min-height:0; display:flex; flex-direction:column; color:var(--dsw-alias-label-primary); background:var(--dsw-alias-bg-base); font-family:system-ui,-apple-system,"Segoe UI",sans-serif; }
.ap-page * { box-sizing:border-box; }
.ap-head { flex:0 0 auto; padding:9px 12px; border-bottom:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); }
.ap-title { font-size:12px; font-weight:600; margin-bottom:8px; }
.ap-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:7px; }
.ap-field { display:flex; flex-direction:column; gap:3px; min-width:0; }
.ap-label { font-size:10px; color:var(--dsw-alias-label-secondary); text-transform:uppercase; letter-spacing:.03em; }
.ap-input, .ap-select { width:100%; height:27px; padding:0 8px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font:11.5px/1 ui-monospace,SFMono-Regular,Consolas,monospace; }
.ap-select { font-family:inherit; }
.ap-row { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-top:8px; }
.ap-check { display:flex; align-items:center; gap:5px; font-size:11.5px; color:var(--dsw-alias-label-secondary); }
.ap-btn { height:27px; padding:0 11px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font-size:12px; font-family:inherit; cursor:pointer; white-space:nowrap; }
.ap-btn:hover:not(:disabled) { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, var(--dsw-alias-bg-layer-2)); border-color:var(--dsw-alias-brand-primary); }
.ap-btn.primary { background:var(--dsw-alias-brand-primary); border-color:var(--dsw-alias-brand-primary); color:var(--dsw-alias-bg-base); font-weight:600; }
.ap-btn:disabled { opacity:.55; cursor:default; }
.ap-body { flex:1 1 auto; min-height:0; overflow:auto; padding:9px 12px; }
.ap-empty { padding:20px 12px; color:var(--dsw-alias-label-secondary); font-size:12px; line-height:1.6; }
.ap-section { margin-top:10px; }
.ap-section-title { font-size:11px; font-weight:600; color:var(--dsw-alias-label-secondary); margin-bottom:5px; }
.ap-cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(190px,1fr)); gap:7px; }
.ap-card { padding:6px 8px; border:1px solid var(--dsw-alias-border-l1); border-radius:6px; background:var(--dsw-alias-bg-layer-1); min-width:0; }
.ap-card .k { font-size:10px; color:var(--dsw-alias-label-secondary); text-transform:uppercase; letter-spacing:.03em; }
.ap-card .v { margin-top:2px; font:11px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace; word-break:break-all; }
.ap-table { width:100%; border-collapse:collapse; font:11px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; }
.ap-table th { position:sticky; top:0; z-index:1; background:var(--dsw-alias-bg-layer-1); color:var(--dsw-alias-label-secondary); font-weight:600; text-align:left; padding:3px 5px; border-bottom:1px solid var(--dsw-alias-border-l1); }
.ap-table td { padding:2px 5px; border-bottom:1px solid color-mix(in srgb, var(--dsw-alias-border-l1) 60%, transparent); vertical-align:top; }
.ap-table td.num { text-align:right; white-space:nowrap; }
.ap-note { padding:4px 0 0; color:var(--dsw-alias-state-warn-primary); font-size:11px; }
.ap-error { padding:8px 12px; border-top:1px solid var(--dsw-alias-border-l1); color:var(--dsw-alias-state-error-primary); font-size:12px; white-space:pre-wrap; }
.ap-pre { margin:6px 0 0; padding:6px 8px; border:1px solid var(--dsw-alias-border-l1); border-radius:6px; background:var(--dsw-alias-bg-layer-1); font:10.5px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; white-space:pre-wrap; word-break:break-all; }
`

    function fmtBytes(value) {
      const n = Number(value) || 0
      if (n >= 1048576) return `${(n / 1048576).toFixed(2)} MiB`
      if (n >= 1024) return `${(n / 1024).toFixed(1)} KiB`
      return `${n} B`
    }

    function messageOf(error) {
      return error instanceof Error ? error.message : String(error)
    }

    function makeViewer(t) {
      return function ArtifactPacker(props) {
        const sessionId = props?.sessionId
        const [source, setSource] = useState('')
        const [output, setOutput] = useState('')
        const [format, setFormat] = useState('zip')
        const [entry, setEntry] = useState('')
        const [note, setNote] = useState('')
        const [exclude, setExclude] = useState('')
        const [overwrite, setOverwrite] = useState(false)
        const [busy, setBusy] = useState(false)
        const [inspecting, setInspecting] = useState(false)
        const [error, setError] = useState(null)
        const [result, setResult] = useState(null)
        const [info, setInfo] = useState(null)
        const [copyStatus, setCopyStatus] = useState('')

        const post = useCallback(async (action, extra = {}) => {
          const response = await fetch(ROUTE, {
            method: 'POST',
            headers: { 'content-type': 'application/json' },
            body: JSON.stringify({ action, sessionId, ...extra }),
          })
          const payload = await response.json().catch(() => ({}))
          if (!response.ok) throw new Error(payload?.error || ('HTTP ' + String(response.status)))
          return payload
        }, [sessionId])

        const runPack = useCallback(async () => {
          if (!source.trim()) { setError(t('source') + ' is required'); return }
          setBusy(true)
          setError(null)
          setInfo(null)
          setCopyStatus('')
          try {
            const payload = await post('pack', {
              path: source.trim(),
              output: output.trim() || undefined,
              format,
              entry: format === 'sfx' ? entry.trim() : undefined,
              description: format === 'sfx' ? note.trim() : undefined,
              exclude: exclude.trim() || undefined,
              overwrite,
            })
            setResult(payload)
          } catch (caught) {
            setResult(null)
            setError(messageOf(caught))
          } finally {
            setBusy(false)
          }
        }, [post, source, output, format, entry, note, exclude, overwrite, t])

        const runInspect = useCallback(async () => {
          const target = (output || result?.output || '').trim()
          if (!target) { setError(t('output') + ' is required'); return }
          setInspecting(true)
          setError(null)
          setCopyStatus('')
          try {
            setInfo(await post('info', { path: target, limit: 300 }))
          } catch (caught) {
            setInfo(null)
            setError(messageOf(caught))
          } finally {
            setInspecting(false)
          }
        }, [post, result, output, t])

        const copyText = useCallback(async (text) => {
          try {
            if (!navigator.clipboard?.writeText) throw new Error('clipboard unavailable')
            await navigator.clipboard.writeText(text)
            setCopyStatus('copied')
          } catch {
            setCopyStatus('copyFailed')
          }
        }, [])

        const card = (key, label, value) => h('div', { key, className: 'ap-card' }, [
          h('div', { key: 'k', className: 'k' }, label),
          h('div', { key: 'v', className: 'v' }, String(value ?? '—')),
        ])

        const summary = result ? h('div', { key: 'result', className: 'ap-section' }, [
          h('div', { key: 'title', className: 'ap-section-title' }, t('result')),
          h('div', { key: 'cards', className: 'ap-cards' }, [
            card('path', t('path'), result.output),
            card('format', t('formatValue'), result.format),
            card('size', t('size'), `${result.size} ${t('bytes')} (${fmtBytes(result.size)})`),
            card('entries', t('entries'), result.entry_count),
            card('sha', t('sha'), result.sha256),
            result.format === 'sfx' ? card('entry', t('entryValue'), result.entry) : null,
            result.format === 'sfx' ? card('desc', t('descriptionValue'), result.description || '—') : null,
          ].filter(Boolean)),
          h('div', { key: 'actions', className: 'ap-row' }, [
            h('button', { key: 'copy-path', type: 'button', className: 'ap-btn', onClick: () => { void copyText(result.output) } }, t('copy')),
            h('button', { key: 'inspect', type: 'button', className: 'ap-btn', disabled: inspecting, onClick: () => { void runInspect() } }, inspecting ? t('inspecting') : t('inspect')),
            copyStatus ? h('span', { key: 'copied', className: 'ap-label' }, copyStatus === 'copied' ? t('copied') : t('copyFailed')) : null,
          ]),
        ]) : null

        const infoView = info ? h('div', { key: 'info', className: 'ap-section' }, [
          h('div', { key: 'title', className: 'ap-section-title' }, t('details')),
          h('div', { key: 'cards', className: 'ap-cards' }, [
            card('path', t('path'), info.path),
            card('format', t('formatValue'), info.format),
            card('size', t('size'), `${info.size} ${t('bytes')} (${fmtBytes(info.size)})`),
            card('entries', t('entries'), info.total_entries),
            card('sha', t('sha'), info.sha256),
            info.sfx ? card('payload', t('payload'), `${info.sfx.payload_length} ${t('bytes')}`) : null,
            info.sfx ? card('crc', t('crc'), info.sfx.crc32) : null,
            info.sfx ? card('entry', t('entryValue'), info.sfx.entry) : null,
          ].filter(Boolean)),
          info.sfx ? h('pre', { key: 'sfx', className: 'ap-pre' }, [
            `${t('version')}: ${info.sfx.version}`,
            `${t('method')}: ${info.sfx.method}`,
            `${t('entryValue')}: ${info.sfx.entry}`,
            `${t('descriptionValue')}: ${info.sfx.description || '—'}`,
          ].join('\n')) : null,
          h('table', { key: 'table', className: 'ap-table' }, [
            h('thead', { key: 'head' }, h('tr', null, [t('entries'), t('size'), t('method')].map((name, i) => h('th', { key: i }, name)))),
            h('tbody', { key: 'body' }, (info.entries ?? []).map((item, index) => h('tr', { key: index }, [
              h('td', { key: 'name' }, item.name),
              h('td', { key: 'size', className: 'num' }, String(item.size)),
              h('td', { key: 'method' }, item.method === 8 ? t('deflated') : t('stored')),
            ]))),
          ]),
          info.truncated ? h('div', { key: 'trunc', className: 'ap-note' }, t('truncated')) : null,
        ]) : null

        return h('div', { className: 'ap-page' }, [
          h('style', { key: 'style' }, CSS),
          h('div', { key: 'head', className: 'ap-head' }, [
            h('div', { key: 'title', className: 'ap-title' }, t('title')),
            h('div', { key: 'grid', className: 'ap-grid' }, [
              h('label', { key: 'source', className: 'ap-field' }, [
                h('span', { key: 'label', className: 'ap-label' }, t('source')),
                h('input', { key: 'input', className: 'ap-input', value: source, placeholder: t('sourceDefault'), 'aria-label': t('source'), onInput: (event) => setSource(event.target.value) }),
              ]),
              h('label', { key: 'format', className: 'ap-field' }, [
                h('span', { key: 'label', className: 'ap-label' }, t('format')),
                h('select', { key: 'select', className: 'ap-select', value: format, 'aria-label': t('format'), onChange: (event) => setFormat(event.target.value) }, [
                  h('option', { key: 'zip', value: 'zip' }, t('zip')),
                  h('option', { key: 'sfx', value: 'sfx' }, t('sfx')),
                ]),
              ]),
              h('label', { key: 'output', className: 'ap-field' }, [
                h('span', { key: 'label', className: 'ap-label' }, t('output')),
                h('input', { key: 'input', className: 'ap-input', value: output, placeholder: t('outputDefault'), 'aria-label': t('output'), onInput: (event) => setOutput(event.target.value) }),
              ]),
              h('label', { key: 'entry', className: 'ap-field' }, [
                h('span', { key: 'label', className: 'ap-label' }, t('entry')),
                h('input', { key: 'input', className: 'ap-input', value: entry, disabled: format !== 'sfx', placeholder: t('entryHint'), 'aria-label': t('entry'), onInput: (event) => setEntry(event.target.value) }),
              ]),
              h('label', { key: 'note', className: 'ap-field' }, [
                h('span', { key: 'label', className: 'ap-label' }, t('note')),
                h('input', { key: 'input', className: 'ap-input', value: note, disabled: format !== 'sfx', placeholder: t('noteHint'), 'aria-label': t('note'), onInput: (event) => setNote(event.target.value) }),
              ]),
              h('label', { key: 'exclude', className: 'ap-field' }, [
                h('span', { key: 'label', className: 'ap-label' }, t('exclude')),
                h('input', { key: 'input', className: 'ap-input', value: exclude, placeholder: t('excludeHint'), 'aria-label': t('exclude'), onInput: (event) => setExclude(event.target.value) }),
              ]),
            ]),
            h('div', { key: 'row', className: 'ap-row' }, [
              h('label', { key: 'check', className: 'ap-check' }, [
                h('input', { key: 'box', type: 'checkbox', checked: overwrite, onChange: (event) => setOverwrite(event.target.checked) }),
                t('overwrite'),
              ]),
              h('button', { key: 'pack', type: 'button', className: 'ap-btn primary', disabled: busy, onClick: () => { void runPack() } }, busy ? t('packing') : t('pack')),
              h('button', { key: 'inspect', type: 'button', className: 'ap-btn', disabled: inspecting, onClick: () => { void runInspect() } }, inspecting ? t('inspecting') : t('inspect')),
            ]),
          ]),
          h('div', { key: 'body', className: 'ap-body' }, [
            summary,
            infoView,
            !summary && !infoView ? h('div', { key: 'empty', className: 'ap-empty' }, t('emptyHint')) : null,
          ]),
          error ? h('div', { key: 'error', className: 'ap-error', role: 'alert' }, `${t('error')}: ${error}`) : null,
        ])
      }
    }

    return {
      inject: ['slots', 'locale'],
      apply(ctx) {
        ctx.effect(() => ctx.locale.register('artifactPacker', locales), 'bshubit-artifact-packer: dictionaries')
        const t = ctx.locale.bind('artifactPacker')
        const Viewer = makeViewer(t)
        if (typeof ctx.inject !== 'function') return
        ctx.inject(['sidebarRightTabs'], (child) => {
          try {
            child.effect(() => child.sidebarRightTabs.register({
              id: TAB_ID,
              kind: KIND,
              title: () => t('title'),
              guide: [{ id: 'artifact-packer', order: 41, title: () => t('title'), description: () => t('description') }],
            }), 'bshubit-artifact-packer: tab')
          } catch { /* duplicate registration is non-fatal on reload */ }
        })
        ctx.effect(() => ctx.slots.inject('sidebar.right.pane.tab', () => ctx.slots.register({
          name: 'sidebar.right.pane.tab', key: TAB_ID,
        }, Viewer)), 'bshubit-artifact-packer: body')
      },
      __test: { fmtBytes },
    }
  },
})
