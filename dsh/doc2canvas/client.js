window.__ModuleLoader__.load({
  id: '@bshubit/dsh-doc2canvas',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useCallback, useEffect, useState } = React

    const TAB_ID = '@bshubit/dsh-doc2canvas/viewer'
    const KIND = 'bshubit.doc2canvas'
    const ROUTE = '/api/bshubit/doc2canvas'

    const en = {
      title: 'Doc2Canvas (IR → images / PDF)',
      description: 'Render 58 document formats through bshubit unified IR onto the infinite canvas bitmap, then export PNG/JPEG/GIF/BMP/TIFF/PNM or PDF — offline, no Office dependency.',
      path: 'Document path', pathHint: 'workspace-relative path, e.g. report.pdf or docs/spec.docx',
      format: 'Source format', formatHint: 'optional override, e.g. pdf, docx, markdown',
      imageFormat: 'Image format', width: 'Canvas width', widthHint: 'configured range', height: 'Max height', heightHint: 'configured maximum',
      imageOutput: 'Image output', imageOutputHint: 'optional; default under renderDir', pdfOutput: 'PDF output', pdfOutputHint: 'optional; default sibling .pdf',
      overwrite: 'Overwrite existing output', render: 'Render image', rendering: 'Rendering…', pdf: 'Export PDF', pdfing: 'Exporting PDF…',
      emptyHint: 'Enter a workspace document path, choose an image format, then Render image or Export PDF. Open Advanced settings for font, page and typography controls. The model can call doc2canvas_render, doc2canvas_pdf and doc2canvas_formats.',
      result: 'Canvas result', image: 'Rendered image', imagePreview: 'Canvas preview', fit: 'Fit', zoomOut: '50%', zoomIn: '100%',
      formatValue: 'Format', size: 'Size', dimensions: 'Dimensions', pages: 'Pages', sha: 'SHA-256', copy: 'Copy path', copied: 'Copied',
      copyFailed: 'Copy failed', error: 'Doc2Canvas failed', pdfResult: 'PDF result', bytes: 'bytes', source: 'Source', output: 'Output',
      pathValue: 'Path', noImage: 'No image yet', default: 'default', loadingSettings: 'loading defaults…',
      showAdvanced: 'Advanced settings', hideAdvanced: 'Hide advanced settings', reset: 'Reset to defaults', settingsFailed: 'Could not load server defaults; configured defaults will be used.',
      font: 'Font file', fontHint: 'TTF/OTF/TTC path (workspace-relative; external absolute needs config)',
      margin: 'Page margin', body_size: 'Body size', line_height: 'Line height %',
      h1: 'H1 size', h2: 'H2 size', h3: 'H3 size', code_size: 'Code size', code_line_height: 'Code line height %',
      heading_space_before: 'Heading space before', heading_space_after: 'Heading space after',
      paragraph_space: 'Paragraph space', list_indent: 'List indent', quote_indent: 'Quote indent',
      text_color: 'Text color', page_bg: 'Page background', code_bg: 'Code background', quote_bar: 'Quote bar',
    }
    const zh = {
      title: 'Doc2Canvas（统一 IR → 图片 / PDF）',
      description: '把 58 种文档格式经 bshubit 统一 IR 渲染到无限画布位图，再导出 PNG/JPEG/GIF/BMP/TIFF/PNM 或 PDF；本地离线，不依赖 Office。',
      path: '文档路径', pathHint: '工作区相对路径，例如 report.pdf 或 docs/spec.docx',
      format: '源格式', formatHint: '可选覆盖，例如 pdf、docx、markdown',
      imageFormat: '图片格式', width: '画布宽度', widthHint: '按服务端配置范围', height: '高度上限', heightHint: '按服务端配置上限',
      imageOutput: '图片输出', imageOutputHint: '可选；默认写入 renderDir', pdfOutput: 'PDF 输出', pdfOutputHint: '可选；默认源文件同级 .pdf',
      overwrite: '覆盖已有输出', render: '渲染图片', rendering: '渲染中…', pdf: '导出 PDF', pdfing: '导出 PDF 中…',
      emptyHint: '输入工作区内的文档路径，选择图片格式，然后点击渲染图片或导出 PDF。打开“高级设置”可调整字体、页面边距和排版。模型可调用 doc2canvas_render、doc2canvas_pdf、doc2canvas_formats。',
      result: '画布结果', image: '渲染图片', imagePreview: '画布预览', fit: '适应', zoomOut: '50%', zoomIn: '100%',
      formatValue: '格式', size: '大小', dimensions: '尺寸', pages: '页数', sha: 'SHA-256', copy: '复制路径', copied: '已复制',
      copyFailed: '复制失败', error: 'Doc2Canvas 失败', pdfResult: 'PDF 结果', bytes: '字节', source: '源文件', output: '输出',
      pathValue: '路径', noImage: '还没有图片', default: '默认', loadingSettings: '正在加载默认值…',
      showAdvanced: '高级设置', hideAdvanced: '收起高级设置', reset: '恢复默认值', settingsFailed: '无法读取服务端默认值，将使用配置中的默认值。',
      font: '字体文件', fontHint: 'TTF/OTF/TTC 路径（工作区相对；外部绝对路径需配置）',
      margin: '页面边距', body_size: '正文字号', line_height: '正文行高 %',
      h1: 'H1 字号', h2: 'H2 字号', h3: 'H3 字号', code_size: '代码字号', code_line_height: '代码行高 %',
      heading_space_before: '标题上间距', heading_space_after: '标题下间距',
      paragraph_space: '段落间距', list_indent: '列表缩进', quote_indent: '引用缩进',
      text_color: '文字颜色', page_bg: '页面背景', code_bg: '代码背景', quote_bar: '引用竖线',
    }
    const locales = { en, zh, ja: en, es: en, fr: en, de: en, ru: en, pt: en }

    const CSS = `
.dc-page { height:100%; min-height:0; display:flex; flex-direction:column; color:var(--dsw-alias-label-primary); background:var(--dsw-alias-bg-base); font-family:system-ui,-apple-system,"Segoe UI",sans-serif; }
.dc-page * { box-sizing:border-box; }
.dc-head { flex:0 0 auto; padding:9px 12px; border-bottom:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); }
.dc-title { font-size:12px; font-weight:600; margin-bottom:8px; }
.dc-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:7px; }
.dc-advanced { margin-top:8px; padding-top:8px; border-top:1px dashed var(--dsw-alias-border-l1); }
.dc-field { display:flex; flex-direction:column; gap:3px; min-width:0; }
.dc-label { font-size:10px; color:var(--dsw-alias-label-secondary); text-transform:uppercase; letter-spacing:.03em; }
.dc-input, .dc-select { width:100%; height:27px; padding:0 8px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font:11.5px/1 ui-monospace,SFMono-Regular,Consolas,monospace; }
.dc-select { font-family:inherit; }
.dc-color { width:100%; height:27px; padding:2px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); cursor:pointer; }
.dc-row { display:flex; align-items:center; gap:8px; flex-wrap:wrap; margin-top:8px; }
.dc-check { display:flex; align-items:center; gap:5px; font-size:11.5px; color:var(--dsw-alias-label-secondary); }
.dc-btn { height:27px; padding:0 11px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font-size:12px; font-family:inherit; cursor:pointer; white-space:nowrap; }
.dc-btn:hover:not(:disabled) { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, var(--dsw-alias-bg-layer-2)); border-color:var(--dsw-alias-brand-primary); }
.dc-btn.primary { background:var(--dsw-alias-brand-primary); border-color:var(--dsw-alias-brand-primary); color:var(--dsw-alias-bg-base); font-weight:600; }
.dc-btn:disabled { opacity:.55; cursor:default; }
.dc-body { flex:1 1 auto; min-height:0; overflow:auto; padding:9px 12px; }
.dc-empty { padding:20px 12px; color:var(--dsw-alias-label-secondary); font-size:12px; line-height:1.6; }
.dc-section { margin-top:10px; }
.dc-section-title { font-size:11px; font-weight:600; color:var(--dsw-alias-label-secondary); margin-bottom:5px; }
.dc-cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(190px,1fr)); gap:7px; }
.dc-card { padding:6px 8px; border:1px solid var(--dsw-alias-border-l1); border-radius:6px; background:var(--dsw-alias-bg-layer-1); min-width:0; }
.dc-card .k { font-size:10px; color:var(--dsw-alias-label-secondary); text-transform:uppercase; letter-spacing:.03em; }
.dc-card .v { margin-top:2px; font:11px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace; word-break:break-all; }
.dc-canvas { margin-top:7px; max-height:520px; overflow:auto; border:1px solid var(--dsw-alias-border-l1); border-radius:8px; padding:14px; background:color-mix(in srgb, var(--dsw-alias-bg-layer-2) 72%, transparent); background-image:linear-gradient(45deg, color-mix(in srgb, var(--dsw-alias-border-l1) 35%, transparent) 25%, transparent 25%, transparent 75%, color-mix(in srgb, var(--dsw-alias-border-l1) 35%, transparent) 75%), linear-gradient(45deg, color-mix(in srgb, var(--dsw-alias-border-l1) 35%, transparent) 25%, transparent 25%, transparent 75%, color-mix(in srgb, var(--dsw-alias-border-l1) 35%, transparent) 75%); background-size:18px 18px; background-position:0 0, 9px 9px; }
.dc-canvas-img { display:block; height:auto; margin:0 auto; background:var(--dsw-alias-bg-base); box-shadow:0 2px 16px rgba(0,0,0,.22); }
.dc-note { padding:4px 0 0; color:var(--dsw-alias-state-warn-primary); font-size:11px; }
.dc-error { padding:8px 12px; border-top:1px solid var(--dsw-alias-border-l1); color:var(--dsw-alias-state-error-primary); font-size:12px; white-space:pre-wrap; }
.dc-pre { margin:5px 0; padding:6px 8px; border:1px solid var(--dsw-alias-border-l1); border-radius:6px; background:var(--dsw-alias-bg-layer-1); font:10.5px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; white-space:pre-wrap; word-break:break-all; }
`

    function fmtBytes(value) {
      const n = Number(value) || 0
      if (n >= 1048576) return `${(n / 1048576).toFixed(2)} MiB`
      if (n >= 1024) return `${(n / 1024).toFixed(1)} KiB`
      return `${n} B`
    }
    function messageOf(error) { return error instanceof Error ? error.message : String(error) }
    function rawNumber(value) { return typeof value === 'string' && value.trim().length === 0 ? undefined : value }

    function makeViewer(t) {
      return function Doc2CanvasViewer(props) {
        const sessionId = props?.sessionId
        const [source, setSource] = useState('')
        const [format, setFormat] = useState('')
        const [to, setTo] = useState('')
        const [width, setWidth] = useState('')
        const [height, setHeight] = useState('')
        const [imageOutput, setImageOutput] = useState('')
        const [pdfOutput, setPdfOutput] = useState('')
        const [overwrite, setOverwrite] = useState(false)
        const [advanced, setAdvanced] = useState(false)
        const [settings, setSettings] = useState(null)
        const [settingsError, setSettingsError] = useState('')
        const [font, setFont] = useState('')
        const [margin, setMargin] = useState('')
        const [bodySize, setBodySize] = useState('')
        const [lineHeight, setLineHeight] = useState('')
        const [h1, setH1] = useState('')
        const [h2, setH2] = useState('')
        const [h3, setH3] = useState('')
        const [codeSize, setCodeSize] = useState('')
        const [codeLineHeight, setCodeLineHeight] = useState('')
        const [headingSpaceBefore, setHeadingSpaceBefore] = useState('')
        const [headingSpaceAfter, setHeadingSpaceAfter] = useState('')
        const [paragraphSpace, setParagraphSpace] = useState('')
        const [listIndent, setListIndent] = useState('')
        const [quoteIndent, setQuoteIndent] = useState('')
        const [textColor, setTextColor] = useState('')
        const [pageBg, setPageBg] = useState('')
        const [codeBg, setCodeBg] = useState('')
        const [quoteBar, setQuoteBar] = useState('')
        const [busy, setBusy] = useState(false)
        const [pdfBusy, setPdfBusy] = useState(false)
        const [error, setError] = useState(null)
        const [result, setResult] = useState(null)
        const [pdfResult, setPdfResult] = useState(null)
        const [zoom, setZoom] = useState('fit')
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

        function applyDefaults(defaults) {
          if (!defaults) return
          setTo(defaults.imageFormat ?? '')
          setWidth(String(defaults.width ?? ''))
          setHeight(String(defaults.height ?? ''))
          setFont(defaults.font ?? '')
          setMargin(String(defaults.margin ?? ''))
          setBodySize(String(defaults.body_size ?? ''))
          setLineHeight(String(defaults.line_height ?? ''))
          setH1(String(defaults.h1 ?? ''))
          setH2(String(defaults.h2 ?? ''))
          setH3(String(defaults.h3 ?? ''))
          setCodeSize(String(defaults.code_size ?? ''))
          setCodeLineHeight(String(defaults.code_line_height ?? ''))
          setHeadingSpaceBefore(String(defaults.heading_space_before ?? ''))
          setHeadingSpaceAfter(String(defaults.heading_space_after ?? ''))
          setParagraphSpace(String(defaults.paragraph_space ?? ''))
          setListIndent(String(defaults.list_indent ?? ''))
          setQuoteIndent(String(defaults.quote_indent ?? ''))
          setTextColor(defaults.text_color ?? '')
          setPageBg(defaults.page_bg ?? '')
          setCodeBg(defaults.code_bg ?? '')
          setQuoteBar(defaults.quote_bar ?? '')
        }

        useEffect(() => {
          let cancelled = false
          void (async () => {
            try {
              const data = await post('settings')
              if (cancelled || !data?.defaults) return
              setSettings(data)
              setSettingsError('')
              applyDefaults(data.defaults)
            } catch (caught) {
              if (!cancelled) setSettingsError(messageOf(caught))
            }
          })()
          return () => { cancelled = true }
        }, [post])

        const styleValues = {
          font, margin, body_size: bodySize, line_height: lineHeight, h1, h2, h3,
          code_size: codeSize, code_line_height: codeLineHeight,
          heading_space_before: headingSpaceBefore, heading_space_after: headingSpaceAfter,
          paragraph_space: paragraphSpace, list_indent: listIndent, quote_indent: quoteIndent,
          text_color: textColor, page_bg: pageBg, code_bg: codeBg, quote_bar: quoteBar,
        }

        const runRender = useCallback(async () => {
          if (!source.trim()) { setError(t('path') + ' is required'); return }
          setBusy(true)
          setError(null)
          setPdfResult(null)
          setCopyStatus('')
          try {
            setResult(await post('render', {
              ...styleValues,
              path: source.trim(),
              format: format.trim() || undefined,
              to: to.trim() || undefined,
              width: rawNumber(width),
              height: rawNumber(height),
              output: imageOutput.trim() || undefined,
              overwrite,
              include_base64: true,
            }))
            setZoom('fit')
          } catch (caught) {
            setResult(null)
            setError(messageOf(caught))
          } finally { setBusy(false) }
        }, [post, source, format, to, width, height, imageOutput, overwrite, styleValues, t])

        const runPdf = useCallback(async () => {
          if (!source.trim()) { setError(t('path') + ' is required'); return }
          setPdfBusy(true)
          setError(null)
          setResult(null)
          setCopyStatus('')
          try {
            setPdfResult(await post('pdf', { path: source.trim(), format: format.trim() || undefined, output: pdfOutput.trim() || undefined, overwrite }))
          } catch (caught) {
            setPdfResult(null)
            setError(messageOf(caught))
          } finally { setPdfBusy(false) }
        }, [post, source, format, pdfOutput, overwrite, t])

        const copyPath = useCallback(async (text) => {
          try {
            if (!navigator.clipboard?.writeText) throw new Error('clipboard unavailable')
            await navigator.clipboard.writeText(text)
            setCopyStatus('copied')
          } catch { setCopyStatus('copyFailed') }
        }, [])

        const card = (key, label, value) => h('div', { key, className: 'dc-card' }, [
          h('div', { key: 'k', className: 'k' }, label),
          h('div', { key: 'v', className: 'v' }, String(value ?? '—')),
        ])

        const boundHint = (field) => {
          const bound = settings?.bounds?.[field]
          return bound ? `${bound.min}–${bound.max}` : ''
        }
        const numberField = (field, value, setter, labelKey = field) => h('label', { key: field, className: 'dc-field' }, [
          h('span', { key: 'label', className: 'dc-label' }, t(labelKey)),
          h('input', {
            key: 'input', className: 'dc-input', type: 'number', value,
            min: settings?.bounds?.[field]?.min, max: settings?.bounds?.[field]?.max,
            placeholder: boundHint(field), 'aria-label': t(labelKey),
            onInput: (event) => setter(event.target.value),
          }),
        ])
        const colorField = (field, value, setter, labelKey = field) => h('label', { key: field, className: 'dc-field' }, [
          h('span', { key: 'label', className: 'dc-label' }, t(labelKey)),
          h('input', { key: 'input', className: 'dc-color', type: 'color', value: value || '#000000', 'aria-label': t(labelKey), onInput: (event) => setter(event.target.value) }),
        ])

        const imageStyle = zoom === 'fit' ? { width: '100%' } : { width: `${zoom}%` }
        const resultView = result ? h('div', { key: 'result', className: 'dc-section' }, [
          h('div', { key: 'title', className: 'dc-section-title' }, t('result')),
          h('div', { key: 'cards', className: 'dc-cards' }, [
            card('source', t('source'), `${result.source?.path ?? ''} (${result.source?.format ?? ''})`),
            card('output', t('output'), result.output),
            card('format', t('formatValue'), result.image?.format),
            card('dims', t('dimensions'), `${result.image?.width ?? 0}x${result.image?.height ?? 0}`),
            card('size', t('size'), `${result.image?.bytes ?? 0} ${t('bytes')} (${fmtBytes(result.image?.bytes)})`),
            card('sha', t('sha'), result.image?.sha256),
          ]),
          h('div', { key: 'actions', className: 'dc-row' }, [
            h('button', { key: 'copy', type: 'button', className: 'dc-btn', onClick: () => { void copyPath(result.output) } }, t('copy')),
            copyStatus ? h('span', { key: 'copied', className: 'dc-label' }, copyStatus === 'copied' ? t('copied') : t('copyFailed')) : null,
            h('button', { key: 'fit', type: 'button', className: 'dc-btn' + (zoom === 'fit' ? ' primary' : ''), onClick: () => setZoom('fit') }, t('fit')),
            h('button', { key: 'z50', type: 'button', className: 'dc-btn' + (zoom === 50 ? ' primary' : ''), onClick: () => setZoom(50) }, t('zoomOut')),
            h('button', { key: 'z100', type: 'button', className: 'dc-btn' + (zoom === 100 ? ' primary' : ''), onClick: () => setZoom(100) }, t('zoomIn')),
          ]),
          h('div', { key: 'canvas', className: 'dc-canvas' }, [
            result.base64 ? h('img', { key: 'img', className: 'dc-canvas-img', style: imageStyle, src: `data:${result.image?.mime || 'image/png'};base64,${result.base64}`, alt: t('imagePreview') }) : h('div', { key: 'none', className: 'dc-empty' }, t('noImage')),
          ]),
        ]) : null

        const pdfView = pdfResult ? h('div', { key: 'pdf', className: 'dc-section' }, [
          h('div', { key: 'title', className: 'dc-section-title' }, t('pdfResult')),
          h('div', { key: 'cards', className: 'dc-cards' }, [
            card('source', t('source'), `${pdfResult.source?.path ?? ''} (${pdfResult.source?.format ?? ''})`),
            card('output', t('output'), pdfResult.output),
            card('size', t('size'), `${pdfResult.pdf?.bytes ?? 0} ${t('bytes')} (${fmtBytes(pdfResult.pdf?.bytes)})`),
            card('sha', t('sha'), pdfResult.pdf?.sha256),
          ]),
          h('div', { key: 'actions', className: 'dc-row' }, [
            h('button', { key: 'copy', type: 'button', className: 'dc-btn', onClick: () => { void copyPath(pdfResult.output) } }, t('copy')),
            copyStatus ? h('span', { key: 'copied', className: 'dc-label' }, copyStatus === 'copied' ? t('copied') : t('copyFailed')) : null,
          ]),
        ]) : null

        const imageFormatOptions = settings?.image_formats?.map((item) => item.format) ?? []
        const advancedGrid = advanced ? h('div', { key: 'advanced', className: 'dc-grid dc-advanced' }, [
          h('label', { key: 'font', className: 'dc-field' }, [
            h('span', { key: 'label', className: 'dc-label' }, t('font')),
            h('input', { key: 'input', className: 'dc-input', value: font, placeholder: t('fontHint'), 'aria-label': t('font'), onInput: (event) => setFont(event.target.value) }),
          ]),
          numberField('margin', margin, setMargin),
          numberField('body_size', bodySize, setBodySize),
          numberField('line_height', lineHeight, setLineHeight),
          numberField('h1', h1, setH1),
          numberField('h2', h2, setH2),
          numberField('h3', h3, setH3),
          numberField('code_size', codeSize, setCodeSize),
          numberField('code_line_height', codeLineHeight, setCodeLineHeight),
          numberField('heading_space_before', headingSpaceBefore, setHeadingSpaceBefore),
          numberField('heading_space_after', headingSpaceAfter, setHeadingSpaceAfter),
          numberField('paragraph_space', paragraphSpace, setParagraphSpace),
          numberField('list_indent', listIndent, setListIndent),
          numberField('quote_indent', quoteIndent, setQuoteIndent),
          colorField('text_color', textColor, setTextColor),
          colorField('page_bg', pageBg, setPageBg),
          colorField('code_bg', codeBg, setCodeBg),
          colorField('quote_bar', quoteBar, setQuoteBar),
        ]) : null

        return h('div', { className: 'dc-page' }, [
          h('style', { key: 'style' }, CSS),
          h('div', { key: 'head', className: 'dc-head' }, [
            h('div', { key: 'title', className: 'dc-title' }, t('title')),
            h('div', { key: 'grid', className: 'dc-grid' }, [
              h('label', { key: 'path', className: 'dc-field' }, [
                h('span', { key: 'label', className: 'dc-label' }, t('path')),
                h('input', { key: 'input', className: 'dc-input', value: source, placeholder: t('pathHint'), 'aria-label': t('path'), onInput: (event) => setSource(event.target.value), onKeyDown: (event) => { if (event.key === 'Enter') void runRender() } }),
              ]),
              h('label', { key: 'format', className: 'dc-field' }, [
                h('span', { key: 'label', className: 'dc-label' }, t('format')),
                h('input', { key: 'input', className: 'dc-input', value: format, placeholder: t('formatHint'), 'aria-label': t('format'), onInput: (event) => setFormat(event.target.value) }),
              ]),
              h('label', { key: 'to', className: 'dc-field' }, [
                h('span', { key: 'label', className: 'dc-label' }, t('imageFormat')),
                h('select', { key: 'select', className: 'dc-select', value: to, 'aria-label': t('imageFormat'), onChange: (event) => setTo(event.target.value) }, [
                  h('option', { key: 'default', value: '' }, settings ? t('default') : t('loadingSettings')),
                  ...imageFormatOptions.map((item) => h('option', { key: item, value: item }, item)),
                ]),
              ]),
              numberField('width', width, setWidth),
              numberField('height', height, setHeight),
              h('label', { key: 'out', className: 'dc-field' }, [
                h('span', { key: 'label', className: 'dc-label' }, t('imageOutput')),
                h('input', { key: 'input', className: 'dc-input', value: imageOutput, placeholder: t('imageOutputHint'), 'aria-label': t('imageOutput'), onInput: (event) => setImageOutput(event.target.value) }),
              ]),
              h('label', { key: 'pdfout', className: 'dc-field' }, [
                h('span', { key: 'label', className: 'dc-label' }, t('pdfOutput')),
                h('input', { key: 'input', className: 'dc-input', value: pdfOutput, placeholder: t('pdfOutputHint'), 'aria-label': t('pdfOutput'), onInput: (event) => setPdfOutput(event.target.value) }),
              ]),
            ]),
            advancedGrid,
            settingsError ? h('div', { key: 'settings-error', className: 'dc-note' }, t('settingsFailed')) : null,
            h('div', { key: 'row', className: 'dc-row' }, [
              h('label', { key: 'check', className: 'dc-check' }, [
                h('input', { key: 'box', type: 'checkbox', checked: overwrite, onChange: (event) => setOverwrite(event.target.checked) }),
                t('overwrite'),
              ]),
              h('button', { key: 'advanced-toggle', type: 'button', className: 'dc-btn', onClick: () => setAdvanced(!advanced) }, advanced ? t('hideAdvanced') : t('showAdvanced')),
              h('button', { key: 'reset', type: 'button', className: 'dc-btn', onClick: () => applyDefaults(settings?.defaults) }, t('reset')),
              h('button', { key: 'render', type: 'button', className: 'dc-btn primary', disabled: busy, onClick: () => { void runRender() } }, busy ? t('rendering') : t('render')),
              h('button', { key: 'pdf', type: 'button', className: 'dc-btn', disabled: pdfBusy, onClick: () => { void runPdf() } }, pdfBusy ? t('pdfing') : t('pdf')),
            ]),
          ]),
          h('div', { key: 'body', className: 'dc-body' }, [
            resultView,
            pdfView,
            !resultView && !pdfView ? h('div', { key: 'empty', className: 'dc-empty' }, t('emptyHint')) : null,
          ]),
          error ? h('div', { key: 'error', className: 'dc-error', role: 'alert' }, `${t('error')}: ${error}`) : null,
        ])
      }
    }

    return {
      inject: ['slots', 'locale'],
      apply(ctx) {
        ctx.effect(() => ctx.locale.register('doc2canvas', locales), 'bshubit-doc2canvas: dictionaries')
        const t = ctx.locale.bind('doc2canvas')
        const Viewer = makeViewer(t)
        if (typeof ctx.inject !== 'function') return
        ctx.inject(['sidebarRightTabs'], (child) => {
          try {
            child.effect(() => child.sidebarRightTabs.register({
              id: TAB_ID,
              kind: KIND,
              title: () => t('title'),
              guide: [{ id: 'doc2canvas', order: 42, title: () => t('title'), description: () => t('description') }],
            }), 'bshubit-doc2canvas: tab')
          } catch { /* duplicate registration is non-fatal on reload */ }
        })
        ctx.effect(() => ctx.slots.inject('sidebar.right.pane.tab', () => ctx.slots.register({
          name: 'sidebar.right.pane.tab', key: TAB_ID,
        }, Viewer)), 'bshubit-doc2canvas: body')
      },
      __test: { fmtBytes },
    }
  },
})
