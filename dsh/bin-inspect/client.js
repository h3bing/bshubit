window.__ModuleLoader__.load({
  id: '@bshubit/dsh-bin-inspect',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useCallback, useEffect, useMemo, useRef, useState } = React

    const TAB_ID = '@bshubit/dsh-bin-inspect/viewer'
    const KIND = 'bshubit.bin-inspect'
    const ROUTE = '/api/bshubit/bin-inspect'

    const en = {
      title: 'Binary inspector (PE / ELF / Mach-O / COFF)',
      description: 'Read-only PE/ELF/Mach-O/COFF/archive view: headers, sections, imports/exports, symbols, dependencies, version info, icons, manifests, strings, resources, visuals and hex',
      path: 'Binary path', load: 'Inspect', loading: 'Loading...', scan: 'Scan project',
      scanning: 'Scanning...', refresh: 'Refresh', overview: 'Overview', sections: 'Sections',
      imports: 'Imports', exports: 'Exports', symbols: 'Symbols', strings: 'Strings', hex: 'Hex',
      format: 'Format', kind: 'Kind', machine: 'Machine', entry: 'Entry', imageBase: 'Image base',
      size: 'Size', sha256: 'SHA-256', md5: 'MD5', timestamp: 'Timestamp', subsystem: 'Subsystem',
      signature: 'Signature', present: 'present', absent: 'none', overlay: 'Overlay',
      buildId: 'Build ID', pdb: 'PDB', comment: 'Comment', deps: 'Dependencies',
      resources: 'Resources', version: 'Version', description: 'Description', company: 'Company',
      icons: 'Icons', manifest: 'Manifest', level: 'Level', dpi: 'DPI', supportedOS: 'Supported OS',
      manifestXml: 'Manifest XML', noManifest: 'No manifest', noVersion: 'No version info', icon: 'Icon',
      anomalies: 'Anomalies', platform: 'Platform', toolchain: 'Toolchain', checksum: 'Checksum',
      security: 'Security', modules: 'Modules', severity: 'Severity', code: 'Code', message: 'Message',
      noAnomalies: 'No anomalies reported', dotnet: '.NET', data: 'Data',
      resourcesList: 'Resource entries', resourceDetail: 'Resource detail', decodeBase64: 'Decode Base64',
      copyJson: 'Copy JSON', copied: 'Copied', copyFailed: 'Copy failed', authenticode: 'Authenticode', verifySignature: 'Verify signature', verifying: 'Verifying…',
      emptyHint: 'Enter a workspace-relative path, or click Scan project to find binaries.',
      render: 'Visual', renderHint: 'PNG visualisation: sections, entropy, icon, bitmap', renderLoading: 'Rendering...',
      noData: 'No data', filter: 'Filter', offset: 'Offset', length: 'Length', prev: 'Prev',
      next: 'Next', open: 'Open at offset', scanResults: 'Scan results', noScan: 'No binaries found',
      truncated: 'Results truncated', error: 'Inspection failed', bytes: 'bytes', entropy: 'Entropy',
      flags: 'Flags', module: 'Module', name: 'Name', ordinal: 'Ordinal', rva: 'RVA', forward: 'Forward',
      value: 'Value', bind: 'Bind', type: 'Type', source: 'Source', text: 'Text', count: 'count',
    }
    const zh = {
      title: '二进制检查器（PE / ELF / Mach-O / COFF）',
      description: '只读查看 PE/ELF/Mach-O/COFF/归档：文件头、节区、导入导出、符号、依赖、版本信息、图标、清单、字符串、资源、可视化与十六进制',
      path: '二进制路径', load: '检查', loading: '加载中…', scan: '扫描项目',
      scanning: '扫描中…', refresh: '刷新', overview: '概览', sections: '节区',
      imports: '导入', exports: '导出', symbols: '符号', strings: '字符串', hex: '十六进制',
      format: '格式', kind: '类型', machine: '机器', entry: '入口', imageBase: '镜像基址',
      size: '大小', sha256: 'SHA-256', md5: 'MD5', timestamp: '时间戳', subsystem: '子系统',
      signature: '签名', present: '存在', absent: '无', overlay: '覆盖区',
      buildId: '构建 ID', pdb: 'PDB', comment: '注释', deps: '依赖',
      resources: '资源', version: '版本', description: '描述', company: '公司',
      icons: '图标', manifest: '清单', level: '级别', dpi: 'DPI', supportedOS: '支持的 OS',
      manifestXml: '清单 XML', noManifest: '无清单', noVersion: '无版本信息', icon: '图标',
      anomalies: '异常', platform: '平台', toolchain: '编译链', checksum: '校验和',
      security: '安全', modules: '模块', severity: '级别', code: '代码', message: '信息',
      noAnomalies: '未发现异常', dotnet: '.NET', data: '数据',
      resourcesList: '资源条目', resourceDetail: '资源详情', decodeBase64: '解码 Base64',
      copyJson: '复制 JSON', copied: '已复制', copyFailed: '复制失败', authenticode: 'Authenticode', verifySignature: '校验签名', verifying: '校验中…',
      emptyHint: '输入工作区内的相对路径，或点击“扫描项目”查找二进制文件。',
      render: '可视化', renderHint: 'PNG 可视化：节区布局、熵热力图、图标、位图', renderLoading: '渲染中…',
      noData: '暂无数据', filter: '过滤', offset: '偏移', length: '长度', prev: '上一页',
      next: '下一页', open: '打开到偏移', scanResults: '扫描结果', noScan: '未发现二进制',
      truncated: '结果已截断', error: '检查失败', bytes: '字节', entropy: '熵',
      flags: '标志', module: '模块', name: '名称', ordinal: '序号', rva: 'RVA', forward: '转发',
      value: '值', bind: '绑定', type: '类型', source: '来源', text: '文本', count: '数量',
    }
    const locales = { en, zh, ja: en, es: en, fr: en, de: en, ru: en, pt: en }

    const CSS = `
.bi-page { height:100%; min-height:0; display:flex; flex-direction:column; color:var(--dsw-alias-label-primary); background:var(--dsw-alias-bg-base); font-family:system-ui,-apple-system,"Segoe UI",sans-serif; }
.bi-page * { box-sizing:border-box; }
.bi-head { flex:0 0 auto; display:flex; align-items:center; gap:7px; flex-wrap:wrap; padding:8px 12px; border-bottom:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); }
.bi-title { font-size:12px; font-weight:600; white-space:nowrap; }
.bi-path { flex:1 1 220px; min-width:140px; height:26px; padding:0 8px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font:11.5px/1 ui-monospace,SFMono-Regular,Consolas,monospace; }
.bi-btn { height:26px; padding:0 10px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font-size:12px; font-family:inherit; cursor:pointer; white-space:nowrap; }
.bi-btn:hover:not(:disabled) { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, var(--dsw-alias-bg-layer-2)); border-color:var(--dsw-alias-brand-primary); }
.bi-btn.primary { background:var(--dsw-alias-brand-primary); border-color:var(--dsw-alias-brand-primary); color:var(--dsw-alias-bg-base); font-weight:600; }
.bi-btn:disabled { opacity:.55; cursor:default; }
.bi-tabs { flex:0 0 auto; display:flex; align-items:center; gap:3px; flex-wrap:wrap; padding:4px 10px; border-bottom:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); }
.bi-tab { height:24px; padding:0 8px; border:1px solid transparent; border-radius:5px; background:transparent; color:var(--dsw-alias-label-secondary); font-size:11.5px; font-family:inherit; cursor:pointer; }
.bi-tab:hover { color:var(--dsw-alias-label-primary); background:color-mix(in srgb, var(--dsw-alias-brand-primary) 8%, transparent); }
.bi-tab.active { color:var(--dsw-alias-brand-primary); border-color:var(--dsw-alias-brand-primary); background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, transparent); }
.bi-body { flex:1 1 auto; min-height:0; overflow:auto; padding:8px 12px; }
.bi-cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(190px,1fr)); gap:8px; }
.bi-card { padding:6px 8px; border:1px solid var(--dsw-alias-border-l1); border-radius:6px; background:var(--dsw-alias-bg-layer-1); min-width:0; }
.bi-label { font-size:10px; color:var(--dsw-alias-label-secondary); text-transform:uppercase; letter-spacing:.03em; }
.bi-value { margin-top:2px; font:11.5px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace; word-break:break-all; }
.bi-section { margin-top:10px; }
.bi-section-title { font-size:11px; font-weight:600; color:var(--dsw-alias-label-secondary); margin-bottom:4px; }
.bi-table { width:100%; border-collapse:collapse; font:11px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; }
.bi-table th { position:sticky; top:0; z-index:1; background:var(--dsw-alias-bg-layer-1); color:var(--dsw-alias-label-secondary); font-weight:600; text-align:left; padding:3px 5px; border-bottom:1px solid var(--dsw-alias-border-l1); }
.bi-table td { padding:2px 5px; border-bottom:1px solid color-mix(in srgb, var(--dsw-alias-border-l1) 60%, transparent); vertical-align:top; }
.bi-table tr.clickable { cursor:pointer; }
.bi-table tr.clickable:hover td { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 9%, transparent); }
.bi-mono { font-family:ui-monospace,SFMono-Regular,Consolas,monospace; }
.bi-hex { font:11px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace; }
.bi-hex-line { display:flex; gap:10px; white-space:pre; }
.bi-hex-off { flex:0 0 70px; color:var(--dsw-alias-label-secondary); }
.bi-hex-bytes { flex:0 0 auto; }
.bi-hex-ascii { color:var(--dsw-alias-label-secondary); }
.bi-empty { padding:18px 12px; color:var(--dsw-alias-label-secondary); font-size:12px; }
.bi-error { padding:8px 12px; border-top:1px solid var(--dsw-alias-border-l1); color:var(--dsw-alias-state-error-primary); font-size:12px; white-space:pre-wrap; }
.bi-note { padding:4px 12px 6px; color:var(--dsw-alias-state-warn-primary); font-size:11px; }
.bi-icon { width:64px; height:64px; image-rendering:pixelated; }
.bi-pre { max-height:260px; overflow:auto; padding:6px 8px; border:1px solid var(--dsw-alias-border-l1); border-radius:6px; background:var(--dsw-alias-bg-layer-1); font:10.5px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; white-space:pre-wrap; word-break:break-all; }
.bi-anomaly { display:flex; gap:8px; align-items:flex-start; padding:4px 6px; border-bottom:1px solid color-mix(in srgb, var(--dsw-alias-border-l1) 60%, transparent); font:11px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; }
.bi-anomaly .sev { flex:0 0 52px; font-weight:600; }
.bi-anomaly.error .sev { color:var(--dsw-alias-state-error-primary); }
.bi-anomaly.warn .sev { color:var(--dsw-alias-state-warn-primary); }
.bi-anomaly.info .sev { color:var(--dsw-alias-brand-primary); }
.bi-anomaly .code { flex:0 0 190px; color:var(--dsw-alias-label-secondary); word-break:break-all; }
.bi-anomaly .msg { flex:1 1 auto; min-width:0; word-break:break-word; }
.bi-visual { display:flex; flex-direction:column; gap:8px; }
.bi-visual-img { max-width:100%; height:auto; image-rendering:pixelated; border:1px solid var(--dsw-alias-border-l1); border-radius:6px; background:var(--dsw-alias-bg-layer-1); }
.bi-scan { margin-top:10px; }
.bi-scan-row { display:flex; gap:8px; align-items:center; width:100%; padding:3px 5px; border:0; border-radius:5px; background:transparent; color:var(--dsw-alias-label-primary); font:11px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; text-align:left; cursor:pointer; }
.bi-scan-row:hover { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, transparent); }
.bi-scan-path { flex:1 1 auto; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.bi-scan-meta { color:var(--dsw-alias-label-secondary); }
@media (max-width: 560px) { .bi-path { flex-basis:100%; } }
`

    function messageOf(error) {
      return error instanceof Error ? error.message : String(error)
    }

    function hx(value) {
      return typeof value === 'number' && Number.isFinite(value) ? `0x${value.toString(16)}` : String(value ?? '')
    }

    function makeViewer(t) {
      return function BinViewer(props) {
        const sessionId = props?.sessionId
        const [target, setTarget] = useState('')
        const [busy, setBusy] = useState(false)
        const [scanning, setScanning] = useState(false)
        const [error, setError] = useState(null)
        const [info, setInfo] = useState(null)
        const [strings, setStrings] = useState([])
        const [resourceItems, setResourceItems] = useState([])
        const [resourceDetail, setResourceDetail] = useState(null)
        const [renderImage, setRenderImage] = useState('')
        const [renderMode, setRenderMode] = useState('sections')
        const [renderBusy, setRenderBusy] = useState(false)
        const [hex, setHex] = useState(null)
        const [tab, setTab] = useState('overview')
        const [query, setQuery] = useState('')
        const [offset, setOffset] = useState(0)
        const [length, setLength] = useState(256)
        const [scan, setScan] = useState(null)
        const [verification, setVerification] = useState(null)
        const [verifyBusy, setVerifyBusy] = useState(false)
        const [resourceTotal, setResourceTotal] = useState(0)
        const [copyStatus, setCopyStatus] = useState('')
        const loadSeq = useRef(0)
        const renderSeq = useRef(0)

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

        const loadHex = useCallback(async (nextOffset, nextLength) => {
          const result = await post('hexdump', { path: target, offset: nextOffset, length: nextLength })
          setHex(result)
          setOffset(result.offset)
          setLength(result.length)
          setTab('hex')
        }, [post, target])

        const load = useCallback(async (path) => {
          if (!path) return
          const seq = loadSeq.current + 1
          loadSeq.current = seq
          renderSeq.current += 1
          setBusy(true)
          setError(null)
          setVerification(null)
          setRenderImage('')
          setRenderMode('sections')
          setRenderBusy(false)
          setResourceDetail(null)
          setResourceTotal(0)
          setCopyStatus('')
          try {
            const result = await post('info', { path })
            if (seq !== loadSeq.current) return
            setInfo(result)
            setQuery('')
            const [stringPayload, hexPayload, resourcePayload] = await Promise.all([
              post('strings', { path, limit: 200 }),
              post('hexdump', { path, offset: 0, length: 256 }),
              post('resources', { path, limit: 200 }),
            ])
            if (seq !== loadSeq.current) return
            setStrings(Array.isArray(stringPayload.strings) ? stringPayload.strings : [])
            setResourceItems(Array.isArray(resourcePayload.items) ? resourcePayload.items : [])
            setResourceTotal(Number.isFinite(resourcePayload.total) ? resourcePayload.total : (resourcePayload.items?.length ?? 0))
            setResourceDetail(null)
            setHex(hexPayload)
            setOffset(0)
            setLength(256)
          } catch (caught) {
            if (seq === loadSeq.current) setError(messageOf(caught))
          } finally {
            if (seq === loadSeq.current) setBusy(false)
          }
        }, [post])

        const decodeResource = useCallback(async (item, withBase64) => {
          setBusy(true)
          setError(null)
          try {
            const payload = await post('resources', { path: target, type: String(item.type), name: item.name, limit: 1, include_base64: withBase64, max_bytes: 65536 })
            setResourceDetail(Array.isArray(payload.items) && payload.items.length > 0 ? payload.items[0] : null)
            setCopyStatus('')
          } catch (caught) {
            setError(messageOf(caught))
          } finally {
            setBusy(false)
          }
        }, [post, target])

        const renderVisual = useCallback(async (mode) => {
          if (!target) return
          const seq = renderSeq.current + 1
          renderSeq.current = seq
          setRenderBusy(true)
          setRenderMode(mode)
          setError(null)
          try {
            const payload = await post('render', { path: target, mode })
            if (seq !== renderSeq.current) return
            setRenderImage(payload.base64 ? `data:image/png;base64,${payload.base64}` : '')
          } catch (caught) {
            if (seq === renderSeq.current) setError(messageOf(caught))
          } finally {
            if (seq === renderSeq.current) setRenderBusy(false)
          }
        }, [post, target])

        const copyResource = useCallback(async () => {
          if (!resourceDetail) return
          const text = resourceDetail.format === 'base64'
            ? (resourceDetail.base64 || '')
            : JSON.stringify(resourceDetail.value ?? resourceDetail.text ?? '', null, 1)
          try {
            if (!navigator.clipboard?.writeText) throw new Error('clipboard unavailable')
            await navigator.clipboard.writeText(text)
            setCopyStatus('copied')
          } catch {
            setCopyStatus('copyFailed')
          }
        }, [resourceDetail])

        const verifySignature = useCallback(async () => {
          if (!target) return
          setVerifyBusy(true)
          setError(null)
          try {
            setVerification(await post('verify', { path: target }))
          } catch (caught) {
            setVerification(null)
            setError(messageOf(caught))
          } finally {
            setVerifyBusy(false)
          }
        }, [post, target])

        useEffect(() => { void load(target) }, [])

        const runScan = useCallback(async () => {
          setScanning(true)
          setError(null)
          try {
            setScan(await post('scan', { root: '' }))
          } catch (caught) {
            setError(messageOf(caught))
          } finally {
            setScanning(false)
          }
        }, [post])

        const symbolRows = useMemo(() => {
          if (!info) return []
          if (Array.isArray(info.symbols) && info.symbols.length > 0) return info.symbols
          return [
            ...(info.exports ?? []).map((item) => ({ name: item.name || `#${item.ordinal}`, bind: 'export', type: item.forward ? 'forward' : 'function', value: item.rva, size: 0, module: '' })),
            ...(info.imports ?? []).map((item) => ({ name: item.name || `#${item.ordinal}`, bind: 'import', type: 'function', value: item.iat, size: 0, module: item.module })),
          ]
        }, [info])

        const matches = (text) => query.length === 0 || String(text ?? '').toLowerCase().includes(query.toLowerCase())
        const sections = (info?.sections ?? []).filter((section) => matches(section.name))
        const imports = (info?.imports ?? []).filter((item) => matches(item.name) || matches(item.module))
        const exports = (info?.exports ?? []).filter((item) => matches(item.name) || matches(String(item.ordinal)))
        const symbols = symbolRows.filter((item) => matches(item.name) || matches(item.module))
        const visibleStrings = strings.filter((item) => matches(item.text))

        const card = (key, label, value) => h('div', { key, className: 'bi-card' }, [
          h('div', { key: 'label', className: 'bi-label' }, label),
          h('div', { key: 'value', className: 'bi-value' }, String(value ?? '—')),
        ])

        const table = (key, headers, rows, onRow) => h('table', { key, className: 'bi-table' }, [
          h('thead', { key: 'head' }, h('tr', null, headers.map((name) => h('th', { key: name }, name)))),
          h('tbody', { key: 'body' }, rows.map((row, index) => h('tr', {
            key: index,
            className: onRow ? 'clickable' : '',
            role: onRow ? 'button' : undefined,
            tabIndex: onRow ? 0 : undefined,
            'aria-label': onRow ? `${t('open')} ${row[1] ?? row[0] ?? ''}` : undefined,
            onClick: onRow ? () => onRow(row) : undefined,
            onKeyDown: onRow ? (event) => {
              if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault()
                onRow(row)
              }
            } : undefined,
          }, row.map((cell, cellIndex) => h('td', { key: cellIndex }, String(cell ?? '')))))),
        ])

        const overview = h('div', { key: 'overview' }, [
          h('div', { key: 'cards', className: 'bi-cards' }, [
            card('format', t('format'), `${info?.format ?? '—'}${info?.bits ? ` ${info.bits}-bit` : ''} ${info?.endian ?? ''}`),
            card('kind', t('kind'), info?.kind ?? '—'),
            card('machine', t('machine'), info?.machine_name ?? '—'),
            card('entry', t('entry'), `${hx(info?.entry ?? 0)}${info?.entry_rva !== undefined ? ` (rva ${hx(info.entry_rva)})` : ''}`),
            card('base', t('imageBase'), hx(info?.image_base ?? 0)),
            card('size', t('size'), `${info?.source_size ?? 0} ${t('bytes')}`),
            card('sha', t('sha256'), info?.sha256 ?? '—'),
            card('md5', t('md5'), info?.md5 ?? '—'),
            card('time', t('timestamp'), info?.timestamp_iso || info?.timestamp || '—'),
            card('subsystem', t('subsystem'), info?.subsystem_name ?? info?.subsystem ?? '—'),
            card('sign', t('signature'), info?.signature?.present ? `${t('present')} · ${info.signature.size} B` : t('absent')),
            card('auth', t('authenticode'), info?.security?.authenticode?.present ? `${info.security.authenticode.certificates?.length ?? 0} cert(s) · ${info.security.authenticode.signerCount ?? 0} signer(s)` : '—'),
            card('overlay', t('overlay'), `${info?.overlay?.size ?? 0} B`),
            card('build', t('buildId'), info?.build?.build_id || '—'),
            card('pdb', t('pdb'), info?.build?.pdb || '—'),
            card('comment', t('comment'), info?.build?.comment || '—'),
            card('version', t('version'), info?.resources?.version?.fixed?.fileVersion ?? '—'),
            card('desc', t('description'), info?.resources?.version?.strings?.FileDescription ?? '—'),
            card('company', t('company'), info?.resources?.version?.strings?.CompanyName ?? '—'),
            card('icons', t('icons'), info?.resources?.icons ? String(info.resources.icons.count) : '—'),
            card('manifest', t('manifest'), info?.resources?.manifest?.requestedExecutionLevel || '—'),
            card('platform', t('platform'), info?.platform ? [info.platform.os, info.platform.osabi, info.platform.class, info.platform.subsystem].filter(Boolean).join(' · ') : '—'),
            card('toolchain', t('toolchain'), info?.toolchain ? `${info.toolchain.compiler || '—'}${info.toolchain.linkerVersion ? ` · linker ${info.toolchain.linkerVersion}` : ''}` : '—'),
            card('checksum', t('checksum'), info?.checksum ? `${info.checksum.ok ? 'ok' : 'MISMATCH'} · ${hx(info.checksum.computed)}` : '—'),
            card('security', t('security'), info?.security ? [...(info.security.dllFlags ?? []), ...(info.security.characteristics ?? [])].slice(0, 6).join(', ') || 'none' : '—'),
            card('dotnet', t('dotnet'), info?.dotnet?.present ? `${info.dotnet.runtimeVersion} · ${info.dotnet.metadataVersion || '—'}${info.dotnet.typeCount ? ` · ${info.dotnet.typeCount} types · ${info.dotnet.methodCount} methods` : ''}` : '—'),
            card('modules', t('modules'), info?.modules ? String(info.modules.length) : '—'),
            card('data', t('data'), info?.sizes ? `code=${info.sizes.code} · overlay=${info.sizes.overlay}` : '—'),
          ]),
          h('div', { key: 'deps', className: 'bi-section' }, [
            h('div', { key: 'title', className: 'bi-section-title' }, `${t('deps')} (${(info?.deps ?? []).length})`),
            h('div', { key: 'value', className: 'bi-value' }, (info?.deps ?? []).join(', ') || t('noData')),
          ]),
          h('div', { key: 'verify', className: 'bi-section' }, [
            h('div', { key: 'title', className: 'bi-section-title' }, t('authenticode')),
            h('button', { key: 'btn', type: 'button', className: 'bi-btn', disabled: verifyBusy, onClick: () => { void verifySignature() } }, verifyBusy ? t('verifying') : t('verifySignature')),
            verification ? h('pre', { key: 'result', className: 'bi-pre' }, [
              `status: ${verification.status}`,
              verification.message ? `message: ${verification.message}` : '',
              `subject: ${verification.subject}`,
              `issuer: ${verification.issuer}`,
              verification.notAfter ? `notAfter: ${verification.notAfter}` : '',
              verification.timestampSubject ? `timestampSubject: ${verification.timestampSubject}` : '',
            ].filter(Boolean).join('\n')) : null,
          ]),
        ])

        const sectionsView = table('sections', ['#', t('name'), t('value'), t('size'), t('offset'), t('entropy'), t('flags')],
          sections.map((section) => [
            section.index,
            section.name,
            hx(section.addr ?? section.virtual_address ?? 0),
            section.size ?? section.virtual_size ?? 0,
            hx(section.offset ?? section.raw_pointer ?? 0),
            section.entropy ?? 0,
            section.flags_text ?? '',
          ]), (row) => { const section = sections.find((item) => item.index === row[0]); if (section) void loadHex(section.offset ?? section.raw_pointer ?? 0, 256) })

        const importsView = table('imports', [t('module'), t('name'), t('ordinal'), t('value')],
          imports.map((item) => [item.module, item.name || `#${item.ordinal}`, item.by_ordinal ? item.ordinal : '', hx(item.iat)]))

        const exportsView = table('exports', [t('name'), t('ordinal'), t('rva'), t('forward')],
          exports.map((item) => [item.name || `#${item.ordinal}`, item.ordinal, hx(item.rva), item.forward || '']))

        const symbolsView = table('symbols', [t('name'), t('bind'), t('type'), t('value'), t('size'), t('module')],
          symbols.map((item) => [item.name, item.bind, item.type, hx(item.value ?? 0), item.size ?? 0, item.module ?? '']))

        const stringsView = h('div', { key: 'strings', className: 'bi-mono' },
          visibleStrings.map((item, index) => h('button', {
            key: index, type: 'button', className: 'bi-scan-row', title: t('open'),
            onClick: () => { void loadHex(item.offset, 128) },
          }, [
            h('span', { key: 'off', className: 'bi-scan-meta' }, hx(item.offset)),
            h('span', { key: 'enc', className: 'bi-scan-meta' }, item.encoding ?? ''),
            h('span', { key: 'text', className: 'bi-scan-path' }, item.text),
          ])))

        const hexView = h('div', { key: 'hex' }, [
          h('div', { key: 'controls', className: 'bi-tabs' }, [
            h('button', { key: 'prev', type: 'button', className: 'bi-btn', disabled: busy || offset <= 0, onClick: () => { void loadHex(Math.max(0, offset - length), length) } }, t('prev')),
            h('input', { key: 'offset', className: 'bi-path', value: offset, 'aria-label': t('offset'), onInput: (event) => setOffset(Number(event.target.value) || 0) }),
            h('select', { key: 'len', className: 'bi-path', value: length, 'aria-label': t('length'), onChange: (event) => setLength(Number(event.target.value)) },
              [128, 256, 1024, 4096].map((value) => h('option', { key: value, value }, String(value)))),
            h('button', { key: 'go', type: 'button', className: 'bi-btn', disabled: busy, onClick: () => { void loadHex(offset, length) } }, t('load')),
            h('button', { key: 'next', type: 'button', className: 'bi-btn', disabled: busy, onClick: () => { void loadHex(offset + length, length) } }, t('next')),
          ]),
          h('div', { key: 'dump', className: 'bi-hex' },
            (hex?.lines ?? []).map((line, index) => h('div', { key: index, className: 'bi-hex-line' }, [
              h('span', { key: 'off', className: 'bi-hex-off' }, line.offset.toString(16).padStart(8, '0')),
              h('span', { key: 'hex', className: 'bi-hex-bytes' }, line.hex),
              h('span', { key: 'ascii', className: 'bi-hex-ascii' }, line.ascii),
            ]))),
        ])

        const version = info?.resources?.version
        const icons = info?.resources?.icons
        const manifest = info?.resources?.manifest
        const resourceDetailText = resourceDetail
          ? resourceDetail.format === 'json' ? JSON.stringify(resourceDetail.value, null, 1)
            : resourceDetail.format === 'text' ? resourceDetail.text
              : resourceDetail.format === 'base64' ? resourceDetail.base64 || ''
                : resourceDetail.error || ''
          : ''
        const visibleResources = resourceItems.filter((item) => matches(item.name) || matches(item.typeName)).slice(0, 200)
        const resourcesView = h('div', { key: 'resources' }, [
          h('div', { key: 'version', className: 'bi-section' }, [
            h('div', { key: 'title', className: 'bi-section-title' }, `${t('version')}${version?.fixed ? ' · ' + version.fixed.fileVersion : ''}`),
            version ? table('strings', [t('name'), t('value')], Object.entries(version.strings ?? {}).map(([name, value]) => [name, value]))
              : h('div', { className: 'bi-empty' }, t('noVersion')),
          ]),
          h('div', { key: 'icons', className: 'bi-section' }, [
            h('div', { key: 'title', className: 'bi-section-title' }, `${t('icons')}${icons ? ' · ' + icons.count : ''}`),
            icons?.ico ? h('img', { key: 'img', className: 'bi-icon', src: `data:image/x-icon;base64,${icons.ico}`, alt: t('icon') })
              : h('div', { className: 'bi-empty' }, t('noData')),
          ]),
          h('div', { key: 'manifest', className: 'bi-section' }, [
            h('div', { key: 'title', className: 'bi-section-title' }, t('manifest')),
            manifest ? h('div', null, [
              table('manifest', [t('name'), t('value')], [
                [t('level'), manifest.requestedExecutionLevel || '—'],
                ['uiAccess', manifest.uiAccess || '—'],
                [t('dpi'), manifest.dpiAwareness || manifest.dpiAware || '—'],
                [t('supportedOS'), (manifest.supportedOS ?? []).length],
                ['assemblyIdentity', [manifest.assemblyIdentity?.name, manifest.assemblyIdentity?.version].filter(Boolean).join(' ') || '—'],
                ['longPathAware', manifest.longPathAware || '—'],
                ['activeCodePage', manifest.activeCodePage || '—'],
              ]),
              h('div', { key: 'xml-title', className: 'bi-section-title' }, t('manifestXml')),
              h('pre', { key: 'xml', className: 'bi-pre' }, manifest.raw || ''),
            ]) : h('div', { className: 'bi-empty' }, t('noManifest')),
          ]),
          h('div', { key: 'entries', className: 'bi-section' }, [
            h('div', { key: 'title', className: 'bi-section-title' }, `${t('resourcesList')} · ${visibleResources.length}/${resourceTotal}`),
            ...visibleResources.map((item, index) => h('button', {
              key: index, type: 'button', className: 'bi-scan-row',
              onClick: () => { setResourceDetail(item); setCopyStatus('') },
            }, [
              h('span', { key: 'type', className: 'bi-scan-path' }, `${item.typeName}/${item.name}`),
              h('span', { key: 'meta', className: 'bi-scan-meta' }, `lang ${item.language} · ${item.size} B · ${item.format}`),
            ])),
            resourceDetail ? h('div', { key: 'detail' }, [
              h('div', { key: 'detail-title', className: 'bi-section-title' }, `${t('resourceDetail')} · ${resourceDetail.typeName}/${resourceDetail.name}`),
              h('button', {
                key: 'copy', type: 'button', className: 'bi-btn',
                disabled: resourceDetail.format === 'base64' && !resourceDetail.base64,
                onClick: () => { void copyResource() },
              }, copyStatus === 'copied' ? t('copied') : copyStatus === 'copyFailed' ? t('copyFailed') : t('copyJson')),
              resourceDetail.format === 'base64' && !resourceDetail.base64
                ? h('button', { key: 'b64', type: 'button', className: 'bi-btn', disabled: busy, onClick: () => { void decodeResource(resourceDetail, true) } }, t('decodeBase64'))
                : null,
              h('pre', { key: 'detail-text', className: 'bi-pre' }, resourceDetailText),
            ]) : null,
          ]),
        ])

        const anomalies = info?.anomalies ?? []
        const anomaliesView = h('div', { key: 'anomalies' }, anomalies.length === 0
          ? h('div', { className: 'bi-empty' }, t('noAnomalies'))
          : anomalies.map((item, index) => h('div', { key: index, className: `bi-anomaly ${item.severity}` }, [
            h('span', { key: 'sev', className: 'sev' }, item.severity),
            h('span', { key: 'code', className: 'code' }, item.code),
            h('span', { key: 'msg', className: 'msg' }, item.message),
          ])))

        const renderView = h('div', { key: 'render', className: 'bi-visual' }, [
          h('div', { key: 'actions', className: 'bi-tabs' }, ['sections', 'entropy', 'icon', 'bitmap'].map((mode) => h('button', {
            key: mode,
            type: 'button',
            className: 'bi-btn' + (renderMode === mode ? ' primary' : ''),
            disabled: renderBusy,
            onClick: () => { void renderVisual(mode) },
          }, `${mode}${renderBusy && renderMode === mode ? '…' : ''}`))),
          renderImage
            ? h('img', { key: 'img', className: 'bi-visual-img', src: renderImage, alt: t('render') })
            : h('div', { className: 'bi-empty' }, t('renderHint')),
        ])

        const visibleScanFiles = (scan?.files ?? []).slice(0, 200)
        const scanView = scan ? h('div', { key: 'scan', className: 'bi-scan' }, [
          h('div', { key: 'title', className: 'bi-section-title' }, `${t('scanResults')} (${scan.count})`),
          visibleScanFiles.map((file) => h('button', {
            key: file.path, type: 'button', className: 'bi-scan-row',
            onClick: () => { setTarget(file.path); void load(file.path) },
          }, [
            h('span', { key: 'path', className: 'bi-scan-path' }, file.path),
            h('span', { key: 'meta', className: 'bi-scan-meta' }, `${file.size} B · ${file.label ?? file.format}`),
          ])),
          (scan.files ?? []).length > visibleScanFiles.length ? h('div', { key: 'more', className: 'bi-note' }, t('truncated')) : null,
        ]) : null

        const body = !info
          ? h('div', { className: 'bi-empty' }, busy ? t('loading') : target.trim().length === 0 ? t('emptyHint') : t('noData'))
          : tab === 'overview' ? overview
            : tab === 'sections' ? sectionsView
              : tab === 'imports' ? importsView
                : tab === 'exports' ? exportsView
                  : tab === 'symbols' ? symbolsView
                    : tab === 'strings' ? stringsView
: tab === 'resources' ? resourcesView
: tab === 'anomalies' ? anomaliesView
: tab === 'render' ? renderView
: hexView

        return h('div', { className: 'bi-page' }, [
          h('style', { key: 'style' }, CSS),
          h('div', { key: 'head', className: 'bi-head' }, [
            h('span', { key: 'title', className: 'bi-title' }, t('title')),
            h('input', {
              key: 'path', className: 'bi-path', value: target, placeholder: t('path'),
              'aria-label': t('path'),
              onInput: (event) => setTarget(event.target.value),
              onKeyDown: (event) => { if (event.key === 'Enter') void load(target) },
            }),
            h('button', { key: 'load', type: 'button', className: 'bi-btn primary', disabled: busy, onClick: () => { void load(target) } }, busy ? t('loading') : t('load')),
            h('button', { key: 'scan', type: 'button', className: 'bi-btn', disabled: scanning || busy, onClick: () => { void runScan() } }, scanning ? t('scanning') : t('scan')),
          ]),
          h('div', { key: 'tabs', className: 'bi-tabs', role: 'tablist', 'aria-label': t('title') }, [
['overview', 'sections', 'imports', 'exports', 'symbols', 'strings', 'resources', 'anomalies', 'render', 'hex'].map((name) => h('button', {
              key: name, type: 'button', role: 'tab', 'aria-selected': tab === name, className: 'bi-tab' + (tab === name ? ' active' : ''),
              onClick: () => setTab(name),
            }, t(name))),
            h('input', {
              key: 'filter', className: 'bi-path', value: query, placeholder: t('filter'),
              'aria-label': t('filter'),
              onInput: (event) => setQuery(event.target.value),
            }),
          ]),
          h('div', { key: 'body', className: 'bi-body' }, [
            body,
            info?.truncated ? h('div', { key: 'note', className: 'bi-note' }, t('truncated')) : null,
            scanView,
          ]),
          error ? h('div', { key: 'error', className: 'bi-error', role: 'alert' }, `${t('error')}: ${error}`) : null,
        ])
      }
    }

    return {
      inject: ['slots', 'locale'],
      apply(ctx) {
        ctx.effect(() => ctx.locale.register('binInspect', locales), 'bshubit-bin-inspect: dictionaries')
        const t = ctx.locale.bind('binInspect')
        const Viewer = makeViewer(t)
        if (typeof ctx.inject !== 'function') return
        ctx.inject(['sidebarRightTabs'], (child) => {
          try {
            child.effect(() => child.sidebarRightTabs.register({
              id: TAB_ID,
              kind: KIND,
              title: () => t('title'),
              guide: [{ id: 'bin-inspect', order: 40, title: () => t('title'), description: () => t('description') }],
            }), 'bshubit-bin-inspect: tab')
          } catch { /* duplicate registration is non-fatal on reload */ }
        })
        ctx.effect(() => ctx.slots.inject('sidebar.right.pane.tab', () => ctx.slots.register({
          name: 'sidebar.right.pane.tab', key: TAB_ID,
        }, Viewer)), 'bshubit-bin-inspect: body')
        ctx.inject(['shortcuts'], (child) => {
          const profiles = ['web:windows', 'desktop:windows', 'web:linux', 'desktop:linux', 'web:macos', 'desktop:macos']
          const defaults = Object.fromEntries(profiles.map((profile) => [profile, { code: 'KeyB', modifiers: ['primary', 'alt'] }]))
          try {
            child.effect(() => child.shortcuts.register({
              id: 'bshubit.bin-inspect.open',
              label: () => t('title'),
              aliases: ['bin', 'binary', 'pe', 'elf', 'macho', 'reverse'],
              defaults,
              regions: ['page'],
              modals: [],
              resolve: () => ({ status: 'handled', run: () => { try { ctx.sidebarRight?.openTab?.(KIND) } catch { /* optional */ } } }),
            }), 'bshubit-bin-inspect: shortcut')
          } catch { /* a conflicting binding must not break the plugin */ }
        })
      },
      __test: { hx },
    }
  },
})
