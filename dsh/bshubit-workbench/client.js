window.__ModuleLoader__.load({
  id: '@bshubit/dsh-workbench',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const { useCallback, useEffect, useMemo, useRef, useState } = React

    const PREVIEW_ID = '@bshubit/dsh-workbench/bs-preview'
    const TESTS_ID = '@bshubit/dsh-workbench/tests'
    const TESTS_KIND = 'bshubit.tests'
    const ROUTE = '/api/bshubit/workbench'

    const en = {
      workbench: 'B workbench', check: 'Check', compile: 'Build', run: 'Run',
      running: 'Working...', savedOnly: 'read-only highlight · compiles the saved source',
      success: 'Success', failure: 'Failed', output: 'Output', noOutput: '(no output)',
      truncated: 'Output truncated', timedOut: 'The operation timed out', close: 'Close',
      error: 'Operation failed', pathMissing: 'This preview cannot resolve its file path',
      badge: 'B / BS', source: 'Source', checkTitle: 'Run bs_check on this file',
      compileTitle: 'Compile this file with bshost -o', runTitle: 'Compile and run this file with bshost --run',
      partial: 'Loading remaining text...', diagnose: 'Diagnose', diagnoseTitle: 'Refresh bslsp diagnostics for this file',
      outline: 'Outline', outlineTitle: 'Show top-level symbols', outlineEmpty: 'No symbols',
      cView: 'C', bView: 'B', cTitle: 'Show the generated C99', bTitle: 'Show the B source',
      cLoading: 'Generating C...', problems: 'Problems', noProblems: 'No diagnostics',
      tests: 'B tests', openTests: 'Open B tests', testsHint: 'Run bshubit test cases and negative tests',
      testsTitle: 'B tests', filter: 'Filter cases', runSelected: 'Run selected', runAll: 'Run visible',
      runNegative: 'Negative tests', loading: 'Loading...', noCases: 'No test cases matched',
      pass: 'PASS', fail: 'FAIL', expected: 'expected', firstDiff: 'first difference',
      selectedCount: 'selected', clearResults: 'Clear', menuCheck: 'Check with B', menuCompile: 'Build with B',
      menuRun: 'Run with B', menuDiagnose: 'Diagnose with B', menuOk: 'B workbench', menuFailure: 'B workbench',
      menuNoFile: 'No active .bs file', menuNotBs: 'Not a .bs file',
    }
    const zh = {
      workbench: 'B 工作台', check: '检查', compile: '编译', run: '运行',
      running: '执行中…', savedOnly: '只读高亮 · 编译已保存的源文件',
      success: '成功', failure: '失败', output: '产物', noOutput: '（无输出）',
      truncated: '输出已截断', timedOut: '操作已超时', close: '关闭',
      error: '操作失败', pathMissing: '无法解析当前预览的文件路径',
      badge: 'B / BS', source: '源文件', checkTitle: '对当前文件执行 bs_check',
      compileTitle: '用 bshost -o 编译当前文件', runTitle: '用 bshost --run 编译并运行当前文件',
      partial: '正在加载剩余内容…', diagnose: '诊断', diagnoseTitle: '刷新当前文件的 bslsp 诊断',
      outline: '大纲', outlineTitle: '显示顶层符号', outlineEmpty: '没有符号',
      cView: 'C', bView: 'B', cTitle: '查看生成的 C99', bTitle: '查看 B 源码',
      cLoading: '正在生成 C…', problems: '问题', noProblems: '无诊断',
      tests: 'B 测试', openTests: '打开 B 测试', testsHint: '运行 bshubit 测试用例与负例',
      testsTitle: 'B 测试', filter: '过滤用例', runSelected: '运行选中', runAll: '运行可见',
      runNegative: '负例测试', loading: '加载中…', noCases: '没有匹配的测试用例',
      pass: '通过', fail: '失败', expected: '期望输出', firstDiff: '首个差异',
      selectedCount: '已选', clearResults: '清空', menuCheck: '用 B 检查', menuCompile: '用 B 编译',
      menuRun: '用 B 运行', menuDiagnose: '用 B 诊断', menuOk: 'B 工作台', menuFailure: 'B 工作台',
      menuNoFile: '没有活动的 .bs 文件', menuNotBs: '不是 .bs 文件',
    }
    const locales = { en, zh, ja: en, es: en, fr: en, de: en, ru: en, pt: en }

    const KEYWORDS = new Set([
      'fn', 'let', 'const', 'import', 'if', 'else', 'when', 'loop', 'break', 'continue', 'return',
      'struct', 'view', 'enum', 'true', 'false', 'and', 'or', 'not', 'as', 'extern', 'pub', 'use',
      'mod', 'impl', 'trait', 'match', 'while', 'for', 'in', 'type', 'static', 'mut', 'unsafe',
      'comptime', 'defer', 'switch', 'case', 'default', 'where', 'yield', 'union', 'variant',
    ])
    const TYPES = new Set([
      'I8', 'I16', 'I32', 'I64', 'U8', 'U16', 'U32', 'U64', 'F32', 'F64', 'Bool', 'Void', 'Ptr',
      'Self', 'String', 'CString', 'Slice', 'HubSlice', 'HubIntMap', 'HubIrModel', 'HubMesh', 'HubAudio',
    ])
    const C_KEYWORDS = new Set([
      'if', 'else', 'return', 'break', 'continue', 'for', 'while', 'do', 'switch', 'case', 'default',
      'goto', 'sizeof', 'typedef', 'static', 'extern', 'const', 'volatile', 'register', 'inline',
      'struct', 'union', 'enum', 'signed', 'unsigned', 'void', 'char', 'short', 'int', 'long', 'float',
      'double', 'NULL',
    ])
    const C_TYPES = new Set(['size_t', 'ssize_t', 'int8_t', 'int16_t', 'int32_t', 'int64_t', 'uint8_t', 'uint16_t', 'uint32_t', 'uint64_t', 'FILE'])
    const isIdentStart = (c) => /[A-Za-z_$]/.test(c)
    const isIdent = (c) => /[A-Za-z0-9_$]/.test(c)

    function tokenizeLine(line, lang = 'bs') {
      const out = []
      const keywords = lang === 'c' ? C_KEYWORDS : KEYWORDS
      const types = lang === 'c' ? C_TYPES : TYPES
      let i = 0
      let lastWord = ''
      const push = (type, text) => {
        if (!text) return
        out.push({ type, text })
        if (type === 'plain' || type === 'ident') {
          const m = text.trim()
          if (m.length > 0) lastWord = m
        } else if (type !== 'space') {
          lastWord = ''
        }
      }
      const nextNonSpace = (from) => {
        let j = from
        while (j < line.length && (line[j] === ' ' || line[j] === '\t')) j++
        return j < line.length ? line[j] : ''
      }
      while (i < line.length) {
        const c = line[i]
        if (c === ' ' || c === '\t') {
          let j = i + 1
          while (j < line.length && (line[j] === ' ' || line[j] === '\t')) j++
          push('space', line.slice(i, j))
          i = j
          continue
        }
        if (lang === 'c' && c === '#') {
          push('meta', line.slice(i))
          break
        }
        if (c === '#' || (c === '/' && line[i + 1] === '/')) {
          push('comment', line.slice(i))
          break
        }
        if (c === '"' || c === "'") {
          const quote = c
          let j = i + 1
          while (j < line.length) {
            if (line[j] === '\\') { j += 2; continue }
            if (line[j] === quote) { j += 1; break }
            j += 1
          }
          push('string', line.slice(i, j))
          i = j
          continue
        }
        if (c === '@' && isIdentStart(line[i + 1] || '')) {
          let j = i + 2
          while (j < line.length && isIdent(line[j])) j++
          push('meta', line.slice(i, j))
          i = j
          continue
        }
        if (/[0-9]/.test(c)) {
          let j = i + 1
          if (c === '0' && (line[i + 1] === 'x' || line[i + 1] === 'X')) {
            j = i + 2
            while (j < line.length && /[0-9a-fA-F_]/.test(line[j])) j++
          } else {
            while (j < line.length && /[0-9_]/.test(line[j])) j++
            if (line[j] === '.' && /[0-9]/.test(line[j + 1] || '')) {
              j += 1
              while (j < line.length && /[0-9_]/.test(line[j])) j++
            }
            if ((line[j] === 'e' || line[j] === 'E') && /[+-]?[0-9]/.test((line[j + 1] || '') + (line[j + 2] || ''))) {
              j += 1
              if (line[j] === '+' || line[j] === '-') j += 1
              while (j < line.length && /[0-9]/.test(line[j])) j++
            }
          }
          while (j < line.length && /[iuf][0-9]+/i.test(line.slice(j))) {
            const m = /^[iuf][0-9]+/i.exec(line.slice(j))
            if (!m) break
            j += m[0].length
          }
          push('number', line.slice(i, j))
          i = j
          continue
        }
        if (isIdentStart(c)) {
          let j = i + 1
          while (j < line.length && isIdent(line[j])) j++
          const word = line.slice(i, j)
          let type = 'ident'
          if (keywords.has(word)) type = 'keyword'
          else if (lastWord === 'fn') type = 'function'
          else if (types.has(word) || /^[A-Z][A-Za-z0-9_]*$/.test(word)) type = 'type'
          else if (nextNonSpace(j) === '(') type = 'function'
          else if (nextNonSpace(j) === ':' && nextNonSpace(nextNonSpace(j) === ':' ? j + 2 : j) !== ':') type = 'property'
          push(type, word)
          i = j
          continue
        }
        const two = line.slice(i, i + 2)
        if (['->', '==', '!=', '<=', '>=', '&&', '||', '<<', '>>', '::', '=>', '+=', '-=', '*=', '/=', '..'].includes(two)) {
          push('op', two)
          i += 2
          continue
        }
        push('op', c)
        i += 1
      }
      return out
    }

    function filePathFromAddress(address) {
      try {
        const prefix = 'dsh-resource://file/'
        if (typeof address !== 'string' || !address.startsWith(prefix)) return null
        const end = address.search(/[?#]/)
        const parts = address.slice(prefix.length, end === -1 ? undefined : end).split('/')
        const scope = parts.shift()
        const decoded = parts.map(decodeURIComponent)
        if (scope === 'absolute') {
          const p = decoded.join('/')
          if (/^[A-Za-z]:$/.test(decoded[0] || '')) return p
          return '/' + p
        }
        if (scope === 'session') {
          decoded.shift()
          return decoded.join('/')
        }
      } catch { /* malformed addresses are simply not actionable */ }
      return null
    }

    function messageOf(error) {
      return error instanceof Error ? error.message : String(error)
    }

    const CSS = `
.bs-wb { height:100%; min-height:0; display:flex; flex-direction:column; color:var(--dsw-alias-label-primary); background:var(--dsw-alias-bg-base); font-family:system-ui,-apple-system,"Segoe UI",sans-serif; }
.bs-wb * { box-sizing:border-box; }
.bs-wb-toolbar { position:relative; flex:0 0 auto; display:flex; align-items:center; flex-wrap:wrap; gap:8px; padding:8px 12px; border-bottom:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); }
.bs-wb-brand { display:inline-flex; align-items:center; gap:7px; font-size:12px; font-weight:600; white-space:nowrap; }
.bs-wb-badge { display:inline-flex; align-items:center; justify-content:center; height:20px; padding:0 6px; border-radius:5px; background:color-mix(in srgb, var(--dsw-alias-brand-primary) 16%, var(--dsw-alias-bg-base)); color:var(--dsw-alias-brand-primary); font:600 10px/1 ui-monospace,SFMono-Regular,Consolas,monospace; letter-spacing:.02em; }
.bs-wb-hint { font-size:11px; color:var(--dsw-alias-label-secondary); min-width:0; flex:1 1 120px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.bs-wb-actions { display:inline-flex; align-items:center; gap:6px; margin-left:auto; flex-wrap:wrap; justify-content:flex-end; }
.bs-wb-btn { height:26px; padding:0 10px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font-size:12px; font-family:inherit; cursor:pointer; white-space:nowrap; }
.bs-wb-btn:hover:not(:disabled) { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, var(--dsw-alias-bg-layer-2)); border-color:var(--dsw-alias-brand-primary); }
.bs-wb-btn.primary { background:var(--dsw-alias-brand-primary); border-color:var(--dsw-alias-brand-primary); color:var(--dsw-alias-bg-base); font-weight:600; }
.bs-wb-btn.primary:hover:not(:disabled) { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 88%, var(--dsw-alias-label-primary)); }
.bs-wb-btn.active { border-color:var(--dsw-alias-brand-primary); color:var(--dsw-alias-brand-primary); background:color-mix(in srgb, var(--dsw-alias-brand-primary) 12%, var(--dsw-alias-bg-layer-2)); }
.bs-wb-btn:disabled { opacity:.55; cursor:default; }
.bs-wb-btn:focus-visible { outline:2px solid var(--dsw-alias-brand-primary); outline-offset:1px; }
.bs-wb-scroll { flex:1 1 auto; min-height:0; overflow:auto; padding:8px 0; position:relative; }
.bs-wb-lines { min-width:max-content; font:12.5px/20px ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace; }
.bs-wb-line { display:flex; align-items:flex-start; min-height:20px; }
.bs-wb-line.target { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 14%, transparent); }
.bs-wb-line.issue-error { background:color-mix(in srgb, var(--dsw-alias-state-error-primary) 9%, transparent); }
.bs-wb-line.issue-warn { background:color-mix(in srgb, var(--dsw-alias-state-warn-primary) 9%, transparent); }
.bs-wb-line.issue-error .bs-wb-ln { color:var(--dsw-alias-state-error-primary); font-weight:700; }
.bs-wb-line.issue-warn .bs-wb-ln { color:var(--dsw-alias-state-warn-primary); font-weight:700; }
.bs-wb-ln { flex:0 0 46px; padding-right:10px; text-align:right; color:var(--dsw-alias-label-secondary); user-select:none; opacity:.8; }
.bs-wb-code { flex:1 1 auto; padding-right:16px; white-space:pre; }
.bs-wb.wrap .bs-wb-lines { min-width:0; }
.bs-wb.wrap .bs-wb-code { white-space:pre-wrap; overflow-wrap:anywhere; }
.bs-wb-tok-keyword { color:var(--dsw-alias-brand-primary); font-weight:600; }
.bs-wb-tok-type { color:color-mix(in srgb, var(--dsw-alias-brand-primary) 62%, var(--dsw-alias-label-primary)); }
.bs-wb-tok-string { color:var(--dsw-alias-state-success-primary); }
.bs-wb-tok-number { color:var(--dsw-alias-state-warn-primary); }
.bs-wb-tok-comment { color:var(--dsw-alias-label-secondary); font-style:italic; }
.bs-wb-tok-function { color:color-mix(in srgb, var(--dsw-alias-brand-primary) 68%, var(--dsw-alias-state-success-primary)); }
.bs-wb-tok-meta { color:var(--dsw-alias-state-warn-primary); }
.bs-wb-tok-property { color:color-mix(in srgb, var(--dsw-alias-brand-primary) 45%, var(--dsw-alias-label-primary)); }
.bs-wb-tok-op { color:var(--dsw-alias-label-secondary); }
.bs-wb-outline { position:absolute; z-index:20; top:42px; right:12px; max-height:260px; overflow:auto; min-width:220px; padding:6px; border:1px solid var(--dsw-alias-border-l2); border-radius:8px; background:var(--dsw-alias-bg-layer-2); box-shadow:0 10px 30px rgba(0,0,0,.28); }
.bs-wb-outline button { display:block; width:100%; padding:4px 7px; border:0; border-radius:5px; background:transparent; color:var(--dsw-alias-label-primary); font:11.5px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; text-align:left; cursor:pointer; }
.bs-wb-outline button:hover { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 14%, transparent); }
.bs-wb-problems { flex:0 0 auto; max-height:110px; overflow:auto; padding:5px 12px; border-top:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); font-size:11px; }
.bs-wb-problem { display:block; width:100%; padding:2px 4px; border:0; border-radius:4px; background:transparent; color:var(--dsw-alias-label-primary); font:11px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; text-align:left; cursor:pointer; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.bs-wb-problem:hover { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 12%, transparent); }
.bs-wb-problem.error { color:var(--dsw-alias-state-error-primary); }
.bs-wb-problem.warn { color:var(--dsw-alias-state-warn-primary); }
.bs-wb-result { flex:0 0 auto; max-height:42%; min-height:0; display:flex; flex-direction:column; border-top:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); }
.bs-wb-result-head { flex:0 0 auto; display:flex; align-items:center; gap:8px; flex-wrap:wrap; padding:7px 12px; font-size:11px; }
.bs-wb-status { font-weight:600; }
.bs-wb-status.ok { color:var(--dsw-alias-state-success-primary); }
.bs-wb-status.error { color:var(--dsw-alias-state-error-primary); }
.bs-wb-meta { color:var(--dsw-alias-label-secondary); font-family:ui-monospace,SFMono-Regular,Consolas,monospace; font-size:10.5px; }
.bs-wb-close { margin-left:auto; height:22px; padding:0 8px; border:1px solid var(--dsw-alias-border-l1); border-radius:5px; background:transparent; color:var(--dsw-alias-label-secondary); font-size:11px; cursor:pointer; }
.bs-wb-path { flex:0 0 auto; padding:0 12px 5px; font:10.5px/15px ui-monospace,SFMono-Regular,Consolas,monospace; color:var(--dsw-alias-label-secondary); word-break:break-all; }
.bs-wb-output { flex:1 1 auto; min-height:52px; max-height:160px; margin:0; padding:8px 12px 10px; overflow:auto; white-space:pre-wrap; overflow-wrap:anywhere; font:11.5px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace; color:var(--dsw-alias-label-primary); }
.bs-wb-note { flex:0 0 auto; padding:0 12px 6px; font-size:11px; color:var(--dsw-alias-state-warn-primary); }
.bs-wb-error { flex:0 0 auto; padding:8px 12px; border-top:1px solid var(--dsw-alias-border-l1); background:color-mix(in srgb, var(--dsw-alias-state-error-primary) 10%, var(--dsw-alias-bg-layer-1)); color:var(--dsw-alias-state-error-primary); font-size:12px; white-space:pre-wrap; }
.bs-wb-empty { padding:16px 12px; color:var(--dsw-alias-label-secondary); font-size:12px; }
.bs-tests { height:100%; min-height:0; display:flex; flex-direction:column; color:var(--dsw-alias-label-primary); background:var(--dsw-alias-bg-base); font-family:system-ui,-apple-system,"Segoe UI",sans-serif; }
.bs-tests * { box-sizing:border-box; }
.bs-tests-head { flex:0 0 auto; display:flex; align-items:center; gap:8px; flex-wrap:wrap; padding:8px 12px; border-bottom:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); }
.bs-tests-title { font-size:12px; font-weight:600; }
.bs-tests-count { font-size:11px; color:var(--dsw-alias-label-secondary); }
.bs-tests-actions { display:inline-flex; gap:6px; margin-left:auto; flex-wrap:wrap; }
.bs-tests-filter { flex:0 0 auto; padding:7px 12px; border-bottom:1px solid var(--dsw-alias-border-l1); }
.bs-tests-filter input { width:100%; height:28px; padding:0 9px; border:1px solid var(--dsw-alias-border-l2); border-radius:6px; background:var(--dsw-alias-bg-layer-2); color:var(--dsw-alias-label-primary); font-size:12px; font-family:inherit; }
.bs-tests-list { flex:1 1 auto; min-height:80px; overflow:auto; padding:4px 8px; }
.bs-tests-row { display:flex; align-items:center; gap:7px; padding:3px 6px; border-radius:5px; font:11.5px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace; }
.bs-tests-row:hover { background:color-mix(in srgb, var(--dsw-alias-brand-primary) 10%, transparent); }
.bs-tests-row input { margin:0; }
.bs-tests-row .name { flex:1 1 auto; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.bs-tests-row .tag { flex:0 0 auto; font-size:10px; color:var(--dsw-alias-label-secondary); }
.bs-tests-row .tag.missing { color:var(--dsw-alias-state-warn-primary); }
.bs-tests-results { flex:0 0 auto; max-height:40%; overflow:auto; border-top:1px solid var(--dsw-alias-border-l1); background:var(--dsw-alias-bg-layer-1); padding:6px 12px; font:11px/1.6 ui-monospace,SFMono-Regular,Consolas,monospace; }
.bs-tests-result { white-space:pre-wrap; overflow-wrap:anywhere; }
.bs-tests-result.ok { color:var(--dsw-alias-state-success-primary); }
.bs-tests-result.error { color:var(--dsw-alias-state-error-primary); }
.bs-tests-error { padding:8px 12px; color:var(--dsw-alias-state-error-primary); font-size:12px; white-space:pre-wrap; }
@media (max-width: 560px) { .bs-wb-hint { display:none; } .bs-wb-actions { margin-left:0; } .bs-wb-toolbar { gap:6px; padding:7px 10px; } }
`

    function SyntaxLine({ line, number, target, issue, lang }) {
      const tokens = useMemo(() => tokenizeLine(line, lang), [line, lang])
      const children = []
      for (let i = 0; i < tokens.length; i++) {
        const token = tokens[i]
        if (token.type === 'space' || token.type === 'ident') children.push(token.text)
        else children.push(h('span', { key: i, className: 'bs-wb-tok-' + token.type }, token.text))
      }
      const severity = issue?.severity === 2 ? 'warn' : issue ? 'error' : ''
      return h('div', {
        className: 'bs-wb-line' + (number === target ? ' target' : '') + (severity ? ' issue-' + severity : ''),
        'data-textpreview-line': number,
        title: issue?.message,
      }, [
        h('span', { key: 'ln', className: 'bs-wb-ln', 'aria-hidden': true }, String(number)),
        h('code', { key: 'code', className: 'bs-wb-code' }, children),
      ])
    }

    function makeWorkbench(t, openTests) {
      return function BsWorkbench(props) {
        const { content, wrap, scrollportRef, resourceAddress, useTabInfo, sessionId, openTests: injectedOpenTests } = props
        const tabInfo = useTabInfo ? useTabInfo() : undefined
        const navigation = tabInfo?.tab?.navigation
        const lineParam = navigation?.params?.line
        const target = typeof lineParam === 'number' ? lineParam : undefined
        const [busy, setBusy] = useState(null)
        const [result, setResult] = useState(null)
        const [error, setError] = useState(null)
        const [view, setView] = useState('bs')
        const [cCode, setCCode] = useState(null)
        const [cBusy, setCBusy] = useState(false)
        const [diagnostics, setDiagnostics] = useState([])
        const [symbols, setSymbols] = useState([])
        const [outlineOpen, setOutlineOpen] = useState(false)
        const [diagBusy, setDiagBusy] = useState(false)
        const [focusLine, setFocusLine] = useState(undefined)
        const busyRef = useRef(null)
        const abortRef = useRef(null)
        const scrollerRef = useRef(null)
        const filePath = useMemo(() => filePathFromAddress(resourceAddress), [resourceAddress])
        const setScrollport = useCallback((element) => {
          scrollerRef.current = element
          scrollportRef(element)
        }, [scrollportRef])
        const text = content.kind === 'text' ? content.text : ''
        const bLines = useMemo(() => {
          if (content.kind !== 'text') return []
          const body = text.endsWith('\n') ? text.slice(0, -1) : text
          return body.length === 0 ? [''] : body.split('\n')
        }, [content, text])
        const cLines = useMemo(() => {
          if (typeof cCode !== 'string') return []
          const body = cCode.endsWith('\n') ? cCode.slice(0, -1) : cCode
          return body.length === 0 ? [''] : body.split('\n')
        }, [cCode])
        const issues = useMemo(() => {
          const map = {}
          for (const item of diagnostics) {
            const current = map[item.line]
            if (!current || item.severity < current.severity) map[item.line] = item
          }
          return map
        }, [diagnostics])

        const scrollToLine = useCallback((line) => {
          setView('bs')
          setFocusLine(line)
          const element = scrollerRef.current?.querySelector('[data-textpreview-line="' + String(line) + '"]')
          if (element && typeof element.scrollIntoView === 'function') element.scrollIntoView({ block: 'center' })
        }, [])

        const post = useCallback(async (action, extra) => {
          const response = await fetch(ROUTE, {
            method: 'POST',
            headers: { 'content-type': 'application/json' },
            body: JSON.stringify({ action, sessionId, path: filePath, ...extra }),
          })
          let payload
          try { payload = await response.json() } catch { payload = { ok: false, error: 'HTTP ' + String(response.status) } }
          if (!response.ok) throw new Error(payload?.error || ('HTTP ' + String(response.status)))
          return payload
        }, [filePath, sessionId])

        const refresh = useCallback(async () => {
          if (!filePath) return
          setDiagBusy(true)
          try {
            const [diag, sym] = await Promise.allSettled([post('diagnose'), post('symbols')])
            if (diag.status === 'fulfilled') setDiagnostics(Array.isArray(diag.value.diagnostics) ? diag.value.diagnostics : [])
            if (sym.status === 'fulfilled') setSymbols(Array.isArray(sym.value.symbols) ? sym.value.symbols : [])
          } finally {
            setDiagBusy(false)
          }
        }, [filePath, post])

        useEffect(() => {
          setDiagnostics([])
          setSymbols([])
          setCCode(null)
          setView('bs')
          if (content.kind === 'text' && content.eof !== false) void refresh()
        }, [filePath, content.kind, content.eof, refresh])

        useEffect(() => () => { abortRef.current?.abort() }, [])

        const run = useCallback(async (action) => {
          if (busyRef.current !== null) return
          if (!filePath) { setError(t('pathMissing')); return }
          busyRef.current = action
          setBusy(action)
          setResult(null)
          setError(null)
          const controller = new AbortController()
          abortRef.current = controller
          try {
            const response = await fetch(ROUTE, {
              method: 'POST',
              headers: { 'content-type': 'application/json' },
              body: JSON.stringify({ action, sessionId, path: filePath }),
              signal: controller.signal,
            })
            let payload
            try { payload = await response.json() } catch { payload = { ok: false, error: 'HTTP ' + String(response.status) } }
            if (!response.ok) throw new Error(payload?.error || ('HTTP ' + String(response.status)))
            setResult(payload)
          } catch (caught) {
            if (caught?.name !== 'AbortError') setError(messageOf(caught))
          } finally {
            if (abortRef.current === controller) abortRef.current = null
            busyRef.current = null
            setBusy(null)
          }
        }, [filePath, sessionId, t])

        const toggleC = useCallback(async () => {
          if (view === 'c') { setView('bs'); return }
          setView('c')
          if (cCode === null && filePath) {
            setCBusy(true)
            try {
              const payload = await post('emit_c')
              setCCode(typeof payload.code === 'string' ? payload.code : '')
            } catch (caught) {
              setError(messageOf(caught))
            } finally {
              setCBusy(false)
            }
          }
        }, [view, cCode, filePath, post])

        if (content.kind !== 'text') return null
        const openTestsAction = injectedOpenTests ?? openTests
        const actionButton = (action, primary) => h('button', {
          type: 'button',
          className: 'bs-wb-btn' + (primary ? ' primary' : ''),
          'data-bs-action': action,
          title: t(action + 'Title'),
          disabled: busy !== null || !filePath,
          onClick: () => { void run(action) },
        }, busy === action ? t('running') : t(action))

        const showC = view === 'c'
        const visibleLines = showC ? cLines : bLines
        const problems = diagnostics.length > 0 ? h('div', {
          key: 'problems', className: 'bs-wb-problems', 'data-bs-problems': diagnostics.length,
        }, diagnostics.slice(0, 12).map((item, index) => h('button', {
          key: index,
          type: 'button',
          className: 'bs-wb-problem ' + (item.severity === 2 ? 'warn' : 'error'),
          title: item.message,
          onClick: () => scrollToLine(item.line),
        }, item.line + ':' + item.character + '  ' + item.message))) : null

        const resultView = result ? h('div', {
          className: 'bs-wb-result', 'data-bs-status': result.ok ? 'ok' : 'error', role: 'status', 'aria-live': 'polite',
        }, [
          h('div', { key: 'head', className: 'bs-wb-result-head' }, [
            h('span', { key: 'status', className: 'bs-wb-status ' + (result.ok ? 'ok' : 'error') }, result.ok ? t('success') : t('failure')),
            h('span', { key: 'meta', className: 'bs-wb-meta' }, t(result.action) + ' · exit ' + String(result.exit_code) + ' · ' + String(result.elapsed_ms) + ' ms'),
            h('button', { key: 'close', type: 'button', className: 'bs-wb-close', onClick: () => setResult(null) }, t('close')),
          ]),
          result.source ? h('div', { key: 'src', className: 'bs-wb-path' }, t('source') + ': ' + result.source) : null,
          result.output_path ? h('div', { key: 'path', className: 'bs-wb-path' }, t('output') + ': ' + result.output_path + ' (' + String(result.bytes ?? 0) + ' B)') : null,
          h('pre', { key: 'out', className: 'bs-wb-output' }, result.output && result.output.trim().length > 0 ? result.output : t('noOutput')),
          result.truncated ? h('div', { key: 'trunc', className: 'bs-wb-note' }, t('truncated')) : null,
          result.timed_out ? h('div', { key: 'timeout', className: 'bs-wb-note' }, t('timedOut')) : null,
        ]) : null

        return h('div', { className: 'bs-wb' + (wrap ? ' wrap' : ''), 'data-bs-workbench': true }, [
          h('style', { key: 'style' }, CSS),
          h('div', { key: 'toolbar', className: 'bs-wb-toolbar' }, [
            h('span', { key: 'brand', className: 'bs-wb-brand' }, [
              h('span', { key: 'badge', className: 'bs-wb-badge' }, t('badge')),
              h('span', { key: 'name' }, t('workbench')),
            ]),
            h('span', { key: 'hint', className: 'bs-wb-hint' }, showC ? t('cTitle') : content.eof === false ? t('partial') : t('savedOnly')),
            h('div', { key: 'actions', className: 'bs-wb-actions' }, [
              actionButton('check', false),
              actionButton('compile', false),
              actionButton('run', true),
              h('button', {
                key: 'diagnose', type: 'button', className: 'bs-wb-btn',
                title: t('diagnoseTitle'), disabled: diagBusy || !filePath,
                onClick: () => { void refresh() },
              }, diagBusy ? t('running') : t('diagnose')),
              h('button', {
                key: 'outline', type: 'button',
                className: 'bs-wb-btn' + (outlineOpen ? ' active' : ''),
                title: t('outlineTitle'), disabled: symbols.length === 0,
                onClick: () => setOutlineOpen(open => !open),
              }, t('outline')),
              h('button', {
                key: 'cview', type: 'button',
                className: 'bs-wb-btn' + (showC ? ' active' : ''),
                title: showC ? t('bTitle') : t('cTitle'),
                disabled: cBusy || !filePath,
                onClick: () => { void toggleC() },
              }, cBusy ? t('cLoading') : showC ? t('bView') : t('cView')),
              typeof openTestsAction === 'function' ? h('button', {
                key: 'tests', type: 'button', className: 'bs-wb-btn',
                title: t('openTests'), onClick: () => openTestsAction(),
              }, t('tests')) : null,
            ]),
            outlineOpen && symbols.length > 0 ? h('div', { key: 'outline', className: 'bs-wb-outline' },
              symbols.map((item, index) => h('button', {
                key: index, type: 'button',
                onClick: () => { setOutlineOpen(false); scrollToLine(item.line) },
              }, item.line + ':' + item.character + '  ' + item.label + ' ' + item.name))) : null,
          ]),
          h('div', {
            key: 'scroller',
            className: 'bs-wb-scroll',
            ref: setScrollport,
            'aria-busy': busy !== null || cBusy,
          }, h('div', { className: 'bs-wb-lines' }, visibleLines.map((line, index) =>
            h(SyntaxLine, {
              key: index + 1, line, number: index + 1, lang: showC ? 'c' : 'bs',
              target: (focusLine ?? target) === undefined ? undefined : focusLine ?? target,
              issue: showC ? undefined : issues[index + 1],
            })))),
          problems,
          error ? h('div', { key: 'error', className: 'bs-wb-error', role: 'alert' }, error) : null,
          resultView,
        ])
      }
    }

    function makeTestsPage(t) {
    return function BsTestsPage(props) {
      const sessionId = props?.sessionId
        const [cases, setCases] = useState([])
        const [loading, setLoading] = useState(true)
        const [filter, setFilter] = useState('')
        const [selected, setSelected] = useState({})
        const [running, setRunning] = useState(false)
        const [results, setResults] = useState([])
        const [error, setError] = useState(null)

        const post = useCallback(async (action, extra) => {
          const response = await fetch(ROUTE, {
            method: 'POST',
            headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ action, sessionId, ...extra }),
          })
          let payload
          try { payload = await response.json() } catch { payload = { ok: false, error: 'HTTP ' + String(response.status) } }
          if (!response.ok) throw new Error(payload?.error || ('HTTP ' + String(response.status)))
          return payload
        }, [sessionId])

        const load = useCallback(async () => {
          setLoading(true)
          setError(null)
          try {
            const payload = await post('test_list')
            setCases(Array.isArray(payload.tests) ? payload.tests : [])
          } catch (caught) {
            setError(messageOf(caught))
          } finally {
            setLoading(false)
          }
        }, [post])

        useEffect(() => { void load() }, [load])

        const visible = useMemo(() => {
          const query = filter.trim().toLowerCase()
          const matched = query.length === 0 ? cases : cases.filter((item) => item.name.toLowerCase().includes(query))
          return matched.slice(0, 200)
        }, [cases, filter])

        const selectedNames = useMemo(() => Object.keys(selected).filter((name) => selected[name]), [selected])

        const runMany = useCallback(async (names) => {
          if (names.length === 0 || running) return
          setRunning(true)
          setError(null)
          const collected = []
          for (const name of names) {
            try {
              const payload = await post('test_run', { name, timeout_ms: 180000 })
              collected.push(payload)
            } catch (caught) {
              collected.push({ name, ok: false, text: messageOf(caught) })
            }
            setResults([...collected])
          }
          setRunning(false)
        }, [post, running])

        const runNegative = useCallback(async () => {
          if (running) return
          setRunning(true)
          setError(null)
          try {
            const payload = await post('test_errors', { timeout_ms: 60000 })
            setResults([{ name: 'negative tests', ok: payload.ok, text: payload.text || '' }])
          } catch (caught) {
            setError(messageOf(caught))
          } finally {
            setRunning(false)
          }
        }, [post, running])

        const toggle = (name) => setSelected(current => ({ ...current, [name]: !current[name] }))

        return h('div', { className: 'bs-tests' }, [
          h('style', { key: 'style' }, CSS),
          h('div', { key: 'head', className: 'bs-tests-head' }, [
            h('span', { key: 'title', className: 'bs-tests-title' }, t('testsTitle')),
            h('span', { key: 'count', className: 'bs-tests-count' }, cases.length + ' · ' + t('selectedCount') + ' ' + String(selectedNames.length)),
            h('div', { key: 'actions', className: 'bs-tests-actions' }, [
              h('button', { key: 'sel', type: 'button', className: 'bs-wb-btn', disabled: running || selectedNames.length === 0, onClick: () => { void runMany(selectedNames) } }, t('runSelected')),
              h('button', { key: 'vis', type: 'button', className: 'bs-wb-btn', disabled: running || visible.length === 0, onClick: () => { void runMany(visible.map((item) => item.name)) } }, t('runAll')),
              h('button', { key: 'neg', type: 'button', className: 'bs-wb-btn', disabled: running, onClick: () => { void runNegative() } }, t('runNegative')),
            ]),
          ]),
          h('div', { key: 'filter', className: 'bs-tests-filter' }, h('input', {
            type: 'search', value: filter, placeholder: t('filter'),
            onInput: (event) => setFilter(event.target.value),
          })),
          h('div', { key: 'list', className: 'bs-tests-list' }, loading
            ? h('div', { className: 'bs-wb-empty' }, t('loading'))
            : visible.length === 0
              ? h('div', { className: 'bs-wb-empty' }, t('noCases'))
              : visible.map((item) => h('label', { key: item.name, className: 'bs-tests-row' }, [
                h('input', { key: 'box', type: 'checkbox', checked: selected[item.name] === true, onChange: () => toggle(item.name) }),
                h('span', { key: 'name', className: 'name', title: item.path }, item.name),
                h('span', { key: 'tag', className: 'tag' + (item.expected.length === 0 ? ' missing' : '') }, item.expected.length === 0 ? 'no expected' : 'baseline'),
              ]))),
          results.length > 0 ? h('div', { key: 'results', className: 'bs-tests-results' },
            results.map((item, index) => h('div', { key: index, className: 'bs-tests-result ' + (item.ok ? 'ok' : 'error') }, item.text || (item.ok ? t('pass') + ' ' + item.name : t('fail') + ' ' + item.name)))) : null,
          error ? h('div', { key: 'error', className: 'bs-tests-error', role: 'alert' }, error) : null,
        ])
      }
    }

    return {
      inject: ['slots', 'locale', 'documentPreviews'],
      apply(ctx) {
        ctx.effect(() => ctx.locale.register('bsWorkbench', locales), 'bshubit-workbench: dictionaries')
        const t = ctx.locale.bind('bsWorkbench')
        const openTests = () => {
          try { ctx.sidebarRight?.openTab?.(TESTS_KIND) } catch { /* the tab registry may not be mounted */ }
        }
        const Component = makeWorkbench(t, openTests)
        const TestsPage = makeTestsPage(t)
        ctx.effect(() => ctx.documentPreviews.register({
          id: PREVIEW_ID,
          extensions: ['bs'],
          priority: 'extension',
          title: () => t('workbench'),
          loading: 'text-pages',
          wrap: true,
          sourceLines: true,
        }), 'bshubit-workbench: preview metadata')
        ctx.effect(() => ctx.slots.inject('sidebar.right.tab.document', () => ctx.slots.register({
          name: 'sidebar.right.tab.document', key: PREVIEW_ID,
          inject: () => ({ openTests }),
        }, Component)), 'bshubit-workbench: preview body')

        if (typeof ctx.inject !== 'function') return

        ctx.inject(['sidebarRightTabs'], (child) => {
          try {
            child.effect(() => child.sidebarRightTabs.register({
              id: TESTS_ID,
              kind: TESTS_KIND,
              title: () => t('tests'),
              guide: [{
                id: 'bshubit-tests', order: 20,
                title: () => t('tests'),
                description: () => t('testsHint'),
              }],
            }), 'bshubit-workbench: tests tab')
          } catch { /* duplicate registration is non-fatal for a reload */ }
        })
        ctx.effect(() => ctx.slots.inject('sidebar.right.pane.tab', () => ctx.slots.register({
          name: 'sidebar.right.pane.tab', key: TESTS_ID,
        }, TestsPage)), 'bshubit-workbench: tests body')

        ctx.inject(['contextMenus'], (child) => {
          const runMenu = async (action, path, sessionId) => {
            try {
              const response = await fetch(ROUTE, {
                method: 'POST',
                headers: { 'content-type': 'application/json' },
                body: JSON.stringify({ action, sessionId, path }),
              })
              let payload
              try { payload = await response.json() } catch { payload = { ok: false, error: 'HTTP ' + String(response.status) } }
              if (!response.ok) throw new Error(payload?.error || ('HTTP ' + String(response.status)))
              const text = String(payload.output || payload.text || '').trim().split('\n')[0] || t(action)
              child.contextMenus.notify((payload.ok ? t('menuOk') : t('menuFailure')) + ' · ' + text, payload.ok === true)
            } catch (caught) {
              child.contextMenus.notify(messageOf(caught), false)
            }
          }
          child.effect(() => child.contextMenus.register({
            id: 'bshubit-workbench.file', target: 'file', order: 150,
            resolve: async ({ path, sessionId }, signal) => {
              signal.throwIfAborted()
              if (typeof path !== 'string' || !path.toLowerCase().endsWith('.bs')) return []
              return [
                { id: 'bs-check', label: t('menuCheck'), failureLabel: t('menuFailure'), run: () => { void runMenu('check', path, sessionId) } },
                { id: 'bs-compile', label: t('menuCompile'), failureLabel: t('menuFailure'), run: () => { void runMenu('compile', path, sessionId) } },
                { id: 'bs-run', label: t('menuRun'), failureLabel: t('menuFailure'), run: () => { void runMenu('run', path, sessionId) } },
                { id: 'bs-diagnose', label: t('menuDiagnose'), failureLabel: t('menuFailure'), run: () => { void runMenu('diagnose', path, sessionId) } },
              ]
            },
          }), 'bshubit-workbench: file menu')
        })

        ctx.inject(['shortcuts'], (child) => {
          const profiles = ['web:windows', 'desktop:windows', 'web:linux', 'desktop:linux', 'web:macos', 'desktop:macos']
          const defaults = (code) => Object.fromEntries(profiles.map((profile) => [profile, { code, modifiers: [] }]))
          const activeTarget = () => {
            try {
              const active = ctx.sidebarRight?.active?.()
              const record = active?.tab ?? active
              const address = record?.address ?? record?.contentId
              return typeof address === 'string' ? { path: filePathFromAddress(address), sessionId: record?.sessionId } : null
            } catch { return null }
          }
          const runShortcut = async (action) => {
            const target = activeTarget()
            if (!target?.path) {
              try { ctx.contextMenus?.notify?.(t('menuNoFile'), false) } catch { /* notification is optional */ }
              return
            }
            try {
              const response = await fetch(ROUTE, {
                method: 'POST',
                headers: { 'content-type': 'application/json' },
                body: JSON.stringify({ action, path: target.path, sessionId: target.sessionId }),
              })
              const payload = await response.json().catch(() => ({}))
              try { ctx.contextMenus?.notify?.((payload.ok ? t('menuOk') : t('menuFailure')) + ' · ' + String(payload.output || '').trim().split('\n')[0], payload.ok === true) } catch { /* optional */ }
            } catch (caught) {
              try { ctx.contextMenus?.notify?.(messageOf(caught), false) } catch { /* optional */ }
            }
          }
          const commands = [
            { id: 'bshubit.tests.open', code: 'F9', label: t('openTests'), run: () => openTests() },
            { id: 'bshubit.check', code: 'F7', label: t('check'), run: () => { void runShortcut('check') } },
            { id: 'bshubit.run', code: 'F5', label: t('run'), run: () => { void runShortcut('run') } },
            { id: 'bshubit.diagnose', code: 'F8', label: t('diagnose'), run: () => { void runShortcut('diagnose') } },
          ]
          for (const command of commands) {
            try {
              child.effect(() => child.shortcuts.register({
                id: command.id,
                label: () => command.label,
                aliases: ['bshubit'],
                defaults: defaults(command.code),
                regions: ['page'],
                modals: [],
                resolve: () => ({ status: 'handled', run: () => command.run() }),
              }), 'bshubit-workbench: shortcut ' + command.id)
            } catch { /* a conflicting binding must not break the plugin */ }
          }
        })
      },
      __test: { tokenizeLine, filePathFromAddress },
    }
  },
})
