/**
 * bshubit workbench — Host half.
 *
 * Registers model-facing B compiler tools and the owner-only HTTP route used by
 * the browser workbench preview. Every source/output lives under the configured
 * bshubit project root; the route executes only check / compile / run on .bs
 * files, with bounded time and output.
 */
import { spawn } from 'node:child_process'
import { promises as fs } from 'node:fs'
import path from 'node:path'

// Keep the local bundle dependency-free: DSH's loader does not resolve
// @deepseek-ai/dsh-tools from a linked workspace package. Build the same raw
// ToolDefinition shape that defineTool emits (parameters is a JSON Schema
// object with a required array; output carries a raw schema and renderer).
function defineTool(options) {
  const properties = {}
  const required = []
  for (const [key, spec] of Object.entries(options.parameters)) {
    const { required: isRequired, ...schema } = spec
    properties[key] = schema
    if (isRequired === true) required.push(key)
  }
  return {
    name: options.name,
    description: options.description,
    parameters: {
      type: 'object',
      properties,
      ...(required.length > 0 ? { required } : {}),
      additionalProperties: false,
    },
    output: {
      schema: options.output.schema,
      render: options.output.render,
    },
    async execute(args, exec) {
      return options.execute(args, exec)
    },
  }
}

export const name = 'bshubit-workbench'
export const inject = ['tools', 'workingDirectory']

const ROUTE = '/api/bshubit/workbench'
const ACTIONS = new Set([
  'check', 'compile', 'run', 'diagnose', 'symbols', 'emit_c',
  'hover', 'definition', 'test_list', 'test_run', 'test_errors', 'repl',
])
const ACTION_HINT = 'check, compile, run, diagnose, symbols, emit_c, hover, definition, test_list, test_run, test_errors, or repl'
const TEST_DIRS = ['tests/cases', 'tests/L1', 'tests/L2', 'tests/L3', 'plans']

function clampInt(value, fallback, min, max) {
  const n = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(n)) return fallback
  return Math.max(min, Math.min(max, Math.trunc(n)))
}

function isInside(root, candidate) {
  const normRoot = process.platform === 'win32' ? root.toLowerCase() : root
  const normCandidate = process.platform === 'win32' ? candidate.toLowerCase() : candidate
  const rel = path.relative(normRoot, normCandidate)
  return rel === '' || (rel !== '..' && !rel.startsWith('..' + path.sep) && !path.isAbsolute(rel))
}

function messageOf(error) {
  return error instanceof Error ? error.message : String(error)
}

function createRuntime(config = {}, rootOverride) {
  const root = path.resolve(rootOverride ?? (typeof config.projectRoot === 'string' && config.projectRoot.trim().length > 0 ? config.projectRoot : process.cwd()))
  const hostRaw = typeof config.bshost === 'string' && config.bshost.length > 0 ? config.bshost : 'bin/bshost.exe'
  const bshost = path.isAbsolute(hostRaw) ? path.resolve(hostRaw) : path.resolve(root, hostRaw)
  const lspRaw = typeof config.bslsp === 'string' && config.bslsp.length > 0 ? config.bslsp : 'bin/bslsp.exe'
  const bslsp = path.isAbsolute(lspRaw) ? path.resolve(lspRaw) : path.resolve(root, lspRaw)
  const defaultTimeoutMs = clampInt(config.defaultTimeoutMs, 30000, 1000, 600000)
  const maxOutputBytes = clampInt(config.maxOutputBytes, 65536, 1024, 1048576)

  async function resolveSource(input) {
    if (typeof input !== 'string' || input.trim().length === 0) throw new Error('source must be a non-empty path under the bshubit project root')
    const candidate = path.isAbsolute(input) ? path.resolve(input) : path.resolve(root, input)
    if (!isInside(root, candidate)) throw new Error('source must stay inside the bshubit project root')
    let real
    try {
      real = await fs.realpath(candidate)
    } catch {
      throw new Error(`source not found: ${input}`)
    }
    const realRoot = await fs.realpath(root).catch(() => root)
    if (!isInside(realRoot, real)) throw new Error('source resolves outside the bshubit project root')
    const st = await fs.stat(real)
    if (!st.isFile()) throw new Error(`source is not a regular file: ${input}`)
    if (path.extname(real).toLowerCase() !== '.bs') throw new Error('source must be a .bs file')
    return real
  }

  async function resolveOutput(input, source, extension = '.exe') {
    let candidate
    if (typeof input === 'string' && input.trim().length > 0) {
      candidate = path.isAbsolute(input) ? path.resolve(input) : path.resolve(root, input)
    } else {
      const stem = path.basename(source, path.extname(source))
      candidate = path.resolve(root, '.temp', 'dsh-workbench', `${stem}${extension}`)
    }
    if (!isInside(root, candidate)) throw new Error('output must stay inside the bshubit project root')
    if (process.platform === 'win32' && path.resolve(candidate).toLowerCase() === path.resolve(source).toLowerCase()) {
      throw new Error('output must not overwrite the source file')
    }
    if (path.extname(candidate).toLowerCase() === '.bs') throw new Error('output must not be a .bs source file')
    return candidate
  }

  function relative(file) {
    return path.relative(root, file).split(path.sep).join('/')
  }

  function fileUri(file) {
    return `file://${file.replace(/\\/g, '/')}`
  }

  function decodeUri(uri) {
    try {
      let value = decodeURIComponent(uri)
      if (value.startsWith('file://')) value = value.slice(7)
      if (value.startsWith('/')) value = value.slice(1)
      return value
    } catch {
      return ''
    }
  }

  function uriPath(uri) {
    return decodeUri(uri).replace(/\\/g, '/').toLowerCase()
  }

  function frameMessage(value) {
    const body = JSON.stringify(value)
    return `Content-Length: ${Buffer.byteLength(body, 'utf8')}\r\n\r\n${body}`
  }

  // One LSP round trip: initialize, didOpen, one request, shutdown, exit. bslsp
  // publishes diagnostics while it processes the open document, so a single
  // batched stdin write collects both the diagnostics and the request result.
  async function runLsp(source, method, paramsOf, options = {}) {
    const text = await fs.readFile(source, 'utf8')
    const uri = fileUri(source)
    const timeoutMs = clampInt(options.timeoutMs, defaultTimeoutMs, 1000, 600000)
    const payload = [
      { jsonrpc: '2.0', id: 1, method: 'initialize', params: {} },
      { jsonrpc: '2.0', method: 'textDocument/didOpen', params: { textDocument: { uri, languageId: 'bs', version: 1, text } } },
      { jsonrpc: '2.0', id: 2, method, params: paramsOf(uri) },
      { jsonrpc: '2.0', id: 99, method: 'shutdown', params: {} },
      { jsonrpc: '2.0', method: 'exit' },
    ].map(frameMessage).join('')

    return new Promise((resolve) => {
      let child
      try {
        child = spawn(bslsp, [], { cwd: root, windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'] })
      } catch (error) {
        resolve({ diagnostics: [], result: null, error: messageOf(error), timedOut: false })
        return
      }
      let stdout = Buffer.alloc(0)
      let stderr = ''
      let settled = false
      let timedOut = false
      const finish = (value) => {
        if (settled) return
        settled = true
        clearTimeout(timer)
        options.signal?.removeEventListener('abort', onAbort)
        resolve(value)
      }
      const kill = () => {
        if (child.pid && process.platform === 'win32') {
          try {
            const killer = spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' })
            killer.on('error', () => {})
            killer.unref()
          } catch { /* best effort; child.kill follows */ }
        }
        try { child.kill('SIGKILL') } catch { /* already gone */ }
      }
      const timer = setTimeout(() => { timedOut = true; kill() }, timeoutMs)
      const onAbort = () => kill()
      if (options.signal) {
        if (options.signal.aborted) onAbort()
        else options.signal.addEventListener('abort', onAbort, { once: true })
      }
      child.stdout.on('data', (chunk) => { stdout = Buffer.concat([stdout, chunk]) })
      child.stderr.on('data', (chunk) => { if (stderr.length < 8192) stderr += chunk.toString('utf8') })
      child.on('error', (error) => finish({ diagnostics: [], result: null, error: messageOf(error), timedOut }))
      child.on('close', () => {
        const diagnostics = []
        let result = null
        const wanted = source.replace(/\\/g, '/').toLowerCase()
        let cursor = 0
        for (;;) {
          const head = stdout.indexOf('Content-Length:', cursor)
          if (head < 0) break
          const separator = stdout.indexOf('\r\n\r\n', head)
          if (separator < 0) break
          const length = Number(stdout.slice(head + 15, separator).toString('ascii').trim())
          if (!Number.isFinite(length) || length < 0) break
          const start = separator + 4
          const body = stdout.slice(start, start + length).toString('utf8')
          cursor = start + length
          let message
          try { message = JSON.parse(body) } catch { continue }
          if (message.method === 'textDocument/publishDiagnostics' && Array.isArray(message.params?.diagnostics)) {
            const path = uriPath(message.params.uri ?? '')
            if (path === '' || path === wanted) diagnostics.push(...message.params.diagnostics)
          }
          if (message.id === 2) result = message.result ?? null
        }
        finish({ diagnostics, result, stderr, timedOut })
      })
      try {
        child.stdin.write(payload)
        child.stdin.end()
      } catch (error) {
        finish({ diagnostics: [], result: null, error: messageOf(error), timedOut })
      }
    })
  }

  function severityLabel(value) {
    if (value === 2) return 'warning'
    if (value === 3) return 'info'
    if (value === 4) return 'hint'
    return 'error'
  }

  function symbolLabel(value) {
    if (value === 5) return 'class'
    if (value === 6) return 'method'
    if (value === 12) return 'fn'
    if (value === 13) return 'let'
    if (value === 14) return 'const'
    if (value === 23) return 'struct'
    return 'symbol'
  }

  function mapDiagnostics(values) {
    return values
      .map((item) => ({
        line: (item.range?.start?.line ?? 0) + 1,
        character: (item.range?.start?.character ?? 0) + 1,
        end_line: (item.range?.end?.line ?? 0) + 1,
        end_character: (item.range?.end?.character ?? 0) + 1,
        severity: typeof item.severity === 'number' ? item.severity : 1,
        message: typeof item.message === 'string' ? item.message : '',
        source: typeof item.source === 'string' ? item.source : 'bytestream',
      }))
      .sort((left, right) => left.line - right.line || left.character - right.character)
  }

  function mapSymbols(value) {
    if (!Array.isArray(value)) return []
    return value
      .filter((item) => item && typeof item.name === 'string')
      .map((item) => ({
        name: item.name,
        kind: typeof item.kind === 'number' ? item.kind : 0,
        label: symbolLabel(item.kind),
        line: (item.range?.start?.line ?? item.selectionRange?.start?.line ?? 0) + 1,
        character: (item.range?.start?.character ?? item.selectionRange?.start?.character ?? 0) + 1,
      }))
      .sort((left, right) => left.line - right.line || left.character - right.character)
  }

  function mapLocations(value, fallback) {
    const items = Array.isArray(value) ? value : value ? [value] : []
    const locations = []
    for (const item of items) {
      const uri = typeof item?.uri === 'string' ? item.uri : ''
      const range = item?.range ?? item?.targetRange
      if (uri.length === 0 || !range) continue
      locations.push({
        path: decodeUri(uri) || relative(fallback),
        line: (range.start?.line ?? 0) + 1,
        character: (range.start?.character ?? 0) + 1,
      })
    }
    return locations
  }

  function runProcess(exe, args, options) {
    return new Promise((resolve) => {
      let child
      let out = ''
      let truncated = false
      let timedOut = false
      let aborted = false
      let settled = false
      const timeoutMs = clampInt(options.timeoutMs, defaultTimeoutMs, 1000, 600000)
      try {
        child = spawn(exe, args, { cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] })
      } catch (error) {
        resolve({ exit_code: -1, output: `spawn error: ${messageOf(error)}`, truncated: false, timed_out: false })
        return
      }
      const append = (chunk) => {
        const text = chunk.toString('utf8').replace(/\r\n/g, '\n')
        if (out.length >= maxOutputBytes) {
          truncated = true
          return
        }
        const room = maxOutputBytes - out.length
        if (text.length > room) {
          out += text.slice(0, room)
          truncated = true
        } else {
          out += text
        }
      }
      const killTree = () => {
        if (child.pid && process.platform === 'win32') {
          try {
            const killer = spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' })
            killer.on('error', () => {})
            killer.unref()
          } catch { /* best effort; child.kill follows */ }
        }
        try { child.kill('SIGKILL') } catch { /* already gone */ }
      }
      const timer = setTimeout(() => {
        timedOut = true
        killTree()
      }, timeoutMs)
      const onAbort = () => {
        aborted = true
        killTree()
      }
      if (options.signal) {
        if (options.signal.aborted) onAbort()
        else options.signal.addEventListener('abort', onAbort, { once: true })
      }
      const finish = (code) => {
        if (settled) return
        settled = true
        clearTimeout(timer)
        options.signal?.removeEventListener('abort', onAbort)
        let exitCode = typeof code === 'number' ? code : 1
        if (timedOut) exitCode = 124
        else if (aborted) exitCode = 130
        resolve({ exit_code: exitCode, output: out, truncated, timed_out: timedOut, aborted })
      }
      child.stdout.on('data', append)
      child.stderr.on('data', append)
      child.on('error', (error) => {
        append(Buffer.from(`\n[spawn error] ${messageOf(error)}\n`))
        finish(-1)
      })
      child.on('close', (code) => finish(code))
    })
  }

  async function runAction(action, input = {}, options = {}) {
    if (!ACTIONS.has(action)) throw new Error(`action must be ${ACTION_HINT}`)
    if (action === 'diagnose' || action === 'symbols' || action === 'hover' || action === 'definition') {
      return runLspAction(action, input, options)
    }
    if (action === 'emit_c') return runEmitC(input, options)
    if (action === 'test_list') return { ok: true, action, tests: await listCaseEntries() }
    if (action === 'test_run') return runCase(input, options)
    if (action === 'test_errors') return runErrorCases(input, options)
    if (action === 'repl') return runString(input, options)
    const started = Date.now()
    const source = await resolveSource(input.source)
    const timeoutMs = clampInt(input.timeout_ms, action === 'run' ? 60000 : defaultTimeoutMs, 1000, 600000)
    let args
    let outputPath
    if (action === 'check') {
      args = [source, '--check']
    } else if (action === 'compile') {
      const output = await resolveOutput(input.output, source)
      outputPath = output
      await fs.mkdir(path.dirname(output), { recursive: true })
      await fs.rm(output, { force: true }).catch(() => {})
      args = [source, '-o', output, ...(input.no_arena === true ? ['--no-arena'] : [])]
    } else {
      args = [source, '--run']
    }
    const run = await runProcess(bshost, args, { timeoutMs, signal: options.signal })
    const elapsed = Date.now() - started
    const result = {
      ok: run.exit_code === 0 && !run.timed_out && !run.aborted,
      action,
      source: path.relative(root, source).split(path.sep).join('/'),
      exit_code: run.exit_code,
      elapsed_ms: elapsed,
      output: run.output,
      truncated: run.truncated,
      timed_out: run.timed_out,
    }
    if (run.aborted) result.aborted = true
    if (outputPath) {
      result.output_path = outputPath
      try {
        const st = await fs.stat(outputPath)
        result.bytes = st.size
        result.ok = result.ok && st.isFile() && st.size > 0
      } catch {
        result.ok = false
        result.bytes = 0
      }
    }
    return result
  }

  async function runLspAction(action, input = {}, options = {}) {
    const started = Date.now()
    const source = await resolveSource(input.source)
    const position = {
      line: Math.max(0, Math.trunc(Number(input.line ?? 1) || 1) - 1),
      character: Math.max(0, Math.trunc(Number(input.character ?? 1) || 1) - 1),
    }
    const method = action === 'hover' ? 'textDocument/hover'
      : action === 'definition' ? 'textDocument/definition'
        : 'textDocument/documentSymbol'
    const paramsOf = action === 'hover' || action === 'definition'
      ? (uri) => ({ textDocument: { uri }, position })
      : (uri) => ({ textDocument: { uri } })
    const lsp = await runLsp(source, method, paramsOf, { signal: options.signal, timeoutMs: input.timeout_ms })
    const elapsed = Date.now() - started
    const diagnostics = mapDiagnostics(lsp.diagnostics)
    const symbols = mapSymbols(lsp.result)
    const errors = diagnostics.filter((item) => item.severity === 1).length
    const warnings = diagnostics.filter((item) => item.severity === 2).length
    const lines = [
      `bslsp · ${action} · ${elapsed} ms`,
      `source: ${relative(source)}`,
    ]
    if (action === 'diagnose') {
      lines[0] = `bslsp · diagnose · ${diagnostics.length} diagnostics · ${errors} error(s), ${warnings} warning(s) · ${elapsed} ms`
      for (const item of diagnostics) lines.push(`  ${item.line}:${item.character}  ${severityLabel(item.severity)}  ${item.message}`)
      if (diagnostics.length === 0) lines.push('  (no diagnostics)')
    } else if (action === 'symbols') {
      lines[0] = `bslsp · symbols · ${symbols.length} symbols · ${elapsed} ms`
      for (const item of symbols) lines.push(`  ${item.line}:${item.character}  ${item.label} ${item.name}`)
      if (symbols.length === 0) lines.push('  (no symbols)')
    } else if (action === 'hover') {
      const contents = lsp.result?.contents
      const text = typeof contents === 'string' ? contents : typeof contents?.value === 'string' ? contents.value : ''
      if (text.length > 0) lines.push('', text.trim())
      else lines.push('  (no hover information)')
    } else {
      const locations = mapLocations(lsp.result, source)
      lines[0] = `bslsp · definition · ${locations.length} location(s) · ${elapsed} ms`
      for (const item of locations) lines.push(`  ${item.path}:${item.line}:${item.character}`)
      if (locations.length === 0) lines.push('  (no definition)')
      return {
        ok: !(lsp.timedOut || lsp.error),
        action,
        source: relative(source),
        exit_code: lsp.timedOut || lsp.error ? 1 : 0,
        elapsed_ms: elapsed,
        locations,
        output: lines.join('\n'),
        text: lines.join('\n'),
        stderr: lsp.stderr,
        truncated: false,
        timed_out: lsp.timedOut,
      }
    }
    if (lsp.error) lines.push('', `lsp error: ${lsp.error}`)
    else if (lsp.timedOut) lines.push('', 'lsp timeout: bslsp did not exit at its deadline')
    const failed = lsp.timedOut || Boolean(lsp.error) || (action === 'diagnose' && errors > 0)
    return {
      ok: !failed,
      action,
      source: relative(source),
      exit_code: failed ? 1 : 0,
      elapsed_ms: elapsed,
      diagnostics,
      symbols,
      output: lines.join('\n'),
      text: lines.join('\n'),
      stderr: lsp.stderr,
      truncated: false,
      timed_out: lsp.timedOut,
    }
  }

  async function runEmitC(input = {}, options = {}) {
    const started = Date.now()
    const source = await resolveSource(input.source)
    const output = await resolveOutput(input.output, source, '.c')
    await fs.mkdir(path.dirname(output), { recursive: true })
    await fs.rm(output, { force: true }).catch(() => {})
    const timeoutMs = clampInt(input.timeout_ms, defaultTimeoutMs, 1000, 600000)
    const run = await runProcess(bshost, [source, '--emit-c', '-o', output], { timeoutMs, signal: options.signal })
    const result = {
      ok: run.exit_code === 0 && !run.timed_out && !run.aborted,
      action: 'emit_c',
      source: relative(source),
      exit_code: run.exit_code,
      elapsed_ms: Date.now() - started,
      output: run.output,
      truncated: run.truncated,
      timed_out: run.timed_out,
      output_path: output,
    }
    if (run.aborted) result.aborted = true
    try {
      const info = await fs.stat(output)
      result.bytes = info.size
      result.ok = result.ok && info.isFile() && info.size > 0
      const text = await fs.readFile(output, 'utf8')
      result.code = text.length > maxOutputBytes ? text.slice(0, maxOutputBytes) : text
      result.preview = text.split('\n').slice(0, 12).join('\n')
    } catch {
      result.ok = false
      result.bytes = 0
    }
    return result
  }

  async function runTest(input = {}, options = {}) {
    if (typeof input.name !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(input.name)) {
      throw new Error('name must be a test case name such as gbcadmcp (letters, digits, _ or -)')
    }
    const testFile = await resolveSource(`tests/cases/${input.name}.bs`)
    const started = Date.now()
    const timeoutMs = clampInt(input.timeout_ms, 180000, 1000, 600000)
    const run = await runProcess(bshost, [testFile, '--run'], { timeoutMs, signal: options.signal })
    return {
      ok: run.exit_code === 0 && !run.timed_out && !run.aborted,
      action: 'test',
      source: path.relative(root, testFile).split(path.sep).join('/'),
      exit_code: run.exit_code,
      elapsed_ms: Date.now() - started,
      output: run.output,
      truncated: run.truncated,
      timed_out: run.timed_out,
    }
  }

  function formatResult(result) {
    if (typeof result.text === 'string') return result.text
    const title = result.ok ? 'OK' : 'FAILED'
    const head = `bs_${result.action === 'compile' ? 'compile' : result.action} · ${title} · exit ${result.exit_code} · ${result.elapsed_ms} ms`
    const lines = [head, `source: ${result.source}`]
    if (result.output_path) lines.push(`output: ${result.output_path}${typeof result.bytes === 'number' ? ` (${result.bytes} bytes)` : ''}`)
    if (result.preview) lines.push('', result.preview)
    if (result.timed_out) lines.push('timeout: the compiler process was stopped at its deadline')
    if (result.truncated) lines.push(`output was truncated at ${maxOutputBytes} bytes`)
    if (result.output && result.output.length > 0) lines.push('', result.output.trimEnd())
    return lines.join('\n')
  }

  async function expectedFor(name) {
    const directory = path.resolve(root, 'tests', 'expected')
    const candidates = process.platform === 'win32'
      ? [`${name}.windows.out`, `${name}.out`]
      : [`${name}.out`]
    for (const candidate of candidates) {
      const file = path.join(directory, candidate)
      if (await fs.stat(file).then((info) => info.isFile()).catch(() => false)) return file
    }
    return ''
  }

  async function listCaseEntries() {
    const entries = []
    for (const directory of TEST_DIRS) {
      const absolute = path.resolve(root, directory)
      let files
      try {
        files = (await fs.readdir(absolute)).filter((name) => name.endsWith('.bs')).sort()
      } catch {
        continue
      }
      for (const file of files) {
        const name = file.slice(0, -3)
        const expected = await expectedFor(name)
        const args = await fs.readFile(path.resolve(root, 'tests', 'cases', `${name}.args`), 'utf8').catch(() => '')
        entries.push({
          name,
          path: relative(path.join(absolute, file)),
          expected: expected.length > 0 ? relative(expected) : '',
          args: args.trim(),
        })
      }
    }
    return entries
  }

  async function findCase(name) {
    for (const directory of TEST_DIRS) {
      const candidate = path.resolve(root, directory, `${name}.bs`)
      if (await fs.stat(candidate).then((info) => info.isFile()).catch(() => false)) return candidate
    }
    return ''
  }

  function normalizeOutput(text) {
    return text.replace(/\r\n/g, '\n').replace(/\n+$/, '')
  }

  function diffSummary(want, got) {
    const wantLines = normalizeOutput(want).split('\n')
    const gotLines = normalizeOutput(got).split('\n')
    const total = Math.max(wantLines.length, gotLines.length)
    for (let index = 0; index < total; index += 1) {
      if (wantLines[index] !== gotLines[index]) {
        return { line: index + 1, want: wantLines.slice(index, index + 3), got: gotLines.slice(index, index + 3) }
      }
    }
    return { line: 0, want: [], got: [] }
  }

  async function runCase(input = {}, options = {}) {
    if (typeof input.name !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(input.name)) {
      throw new Error('name must be a test case name such as gbcadmcp (letters, digits, _ or -)')
    }
    const source = await findCase(input.name)
    if (source.length === 0) throw new Error(`test case not found: ${input.name}`)
    const expectedFile = await expectedFor(input.name)
    if (expectedFile.length === 0) throw new Error(`no expected output for ${input.name}`)
    const extra = (await fs.readFile(path.resolve(root, 'tests', 'cases', `${input.name}.args`), 'utf8').catch(() => '')).trim()
    const extraArgs = extra.length > 0 ? extra.split(/\s+/u) : []
    const started = Date.now()
    const timeoutMs = clampInt(input.timeout_ms, 180000, 1000, 600000)
    const run = await runProcess(bshost, [source, '--run', '--quiet', ...extraArgs], { timeoutMs, signal: options.signal })
    const elapsed = Date.now() - started
    const actual = normalizeOutput(run.output)
    const wanted = normalizeOutput(await fs.readFile(expectedFile, 'utf8').catch(() => ''))
    const matched = actual === wanted
    const passed = run.exit_code === 0 && !run.timed_out && !run.aborted && matched
    const lines = [
      `test ${input.name} · ${passed ? 'PASS' : 'FAIL'} · exit ${run.exit_code} · ${elapsed} ms`,
      `source: ${relative(source)}`,
      `expected: ${relative(expectedFile)}`,
    ]
    if (!matched) {
      const difference = diffSummary(wanted, actual)
      lines.push(`first difference at line ${difference.line}`)
      lines.push(`  want: ${difference.want.join(' | ')}`)
      lines.push(`  got:  ${difference.got.join(' | ')}`)
    }
    if (run.timed_out) lines.push('timeout: the test process was stopped at its deadline')
    return {
      ok: passed,
      action: 'test_run',
      source: relative(source),
      expected: relative(expectedFile),
      exit_code: run.exit_code,
      elapsed_ms: elapsed,
      matched,
      truncated: run.truncated,
      timed_out: run.timed_out,
      text: lines.join('\n'),
    }
  }

  async function listErrorEntries() {
    const directory = path.resolve(root, 'tests', 'errors')
    let files
    try {
      files = (await fs.readdir(directory)).filter((name) => name.endsWith('.bs')).sort()
    } catch {
      return []
    }
    const entries = []
    for (const file of files) {
      const name = file.slice(0, -3)
      const codes = (await fs.readFile(path.join(directory, `${name}.codes`), 'utf8').catch(() => ''))
        .split(/\r?\n/u)
        .map((line) => line.trim())
        .filter((line) => line.length > 0)
      entries.push({ name, path: relative(path.join(directory, file)), codes })
    }
    return entries
  }

  async function runErrorCases(input = {}, options = {}) {
    let entries = await listErrorEntries()
    if (typeof input.name === 'string' && input.name.length > 0) {
      entries = entries.filter((entry) => entry.name === input.name)
      if (entries.length === 0) throw new Error(`negative test not found: ${input.name}`)
    }
    const started = Date.now()
    const results = []
    for (const entry of entries) {
      const runStarted = Date.now()
      const run = await runProcess(bshost, [path.resolve(root, entry.path), '--check', '--quiet'], {
        timeoutMs: clampInt(input.timeout_ms, 60000, 1000, 600000),
        signal: options.signal,
      })
      const missing = entry.codes.filter((code) => !run.output.includes(code))
      results.push({
        name: entry.name,
        ok: missing.length === 0,
        missing,
        exit_code: run.exit_code,
        elapsed_ms: Date.now() - runStarted,
        output: run.output,
      })
    }
    const failed = results.filter((item) => !item.ok)
    const lines = [
      `bs_test_errors · ${results.length - failed.length}/${results.length} passed · ${Date.now() - started} ms`,
    ]
    for (const item of results) {
      lines.push(`  ${item.ok ? 'PASS' : 'FAIL'} ${item.name}${item.ok ? '' : ` (missing ${item.missing.join(', ')})`}`)
    }
    return {
      ok: failed.length === 0,
      action: 'test_errors',
      exit_code: failed.length === 0 ? 0 : 1,
      elapsed_ms: Date.now() - started,
      results,
      truncated: false,
      timed_out: false,
      text: lines.join('\n'),
    }
  }

  async function runString(input = {}, options = {}) {
    if (typeof input.code !== 'string' || input.code.trim().length === 0) {
      throw new Error('code must be a non-empty B source string')
    }
    const started = Date.now()
    const run = await runProcess(bshost, ['--jit', '--string', input.code], {
      timeoutMs: clampInt(input.timeout_ms, 60000, 1000, 600000),
      signal: options.signal,
    })
    const elapsed = Date.now() - started
    const passed = run.exit_code === 0 && !run.timed_out && !run.aborted
    return {
      ok: passed,
      action: 'repl',
      exit_code: run.exit_code,
      elapsed_ms: elapsed,
      output: run.output,
      truncated: run.truncated,
      timed_out: run.timed_out,
      text: `bs_repl · ${passed ? 'OK' : 'FAILED'} · exit ${run.exit_code} · ${elapsed} ms\n\n${run.output.trimEnd()}`,
    }
  }

  const toolDefinitions = [
    defineTool({
      name: 'bs_check',
      description: 'Check a bshubit B source file with bin/bshost.exe --check. Returns exit code and bounded compiler output.',
      parameters: {
        source: { type: 'string', required: true, description: 'A .bs source path relative to the bshubit project root, or an absolute path inside it.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 30000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('check', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_compile',
      description: 'Compile a bshubit .bs source with bin/bshost.exe -o <output>. Writes only inside the project root; default output is .temp/dsh-workbench/<name>.exe. Returns the output path, byte size, exit code, and bounded compiler output.',
      parameters: {
        source: { type: 'string', required: true, description: 'A .bs source path relative to the bshubit project root, or an absolute path inside it.' },
        output: { type: 'string', description: 'Optional executable output path inside the project root. Defaults to .temp/dsh-workbench/<source-stem>.exe.' },
        no_arena: { type: 'boolean', description: 'Pass --no-arena to bshost so the produced executable uses real malloc/free (default false).' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 30000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('compile', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_run',
      description: 'Compile and run a bshubit .bs source through bin/bshost.exe --run (JIT). Returns exit code and bounded stdout/stderr. The source must stay inside the project root.',
      parameters: {
        source: { type: 'string', required: true, description: 'A .bs source path relative to the bshubit project root, or an absolute path inside it.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 60000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('run', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_test',
      description: 'Run one bshubit test case at tests/cases/<name>.bs with bin/bshost.exe --run. Returns exit code, elapsed time, and bounded test output.',
      parameters: {
        name: { type: 'string', required: true, description: 'Test case name without path or .bs suffix, for example gbcadmcp or html_roundtrip.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 180000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runTest(args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_diagnose',
      description: 'Run bin/bslsp.exe (the bshubit language server) over a .bs source and return its LSP publishDiagnostics with 1-based line/column, severity, and message. Use this for structured errors and warnings that --check flattens into text.',
      parameters: {
        source: { type: 'string', required: true, description: 'A .bs source path relative to the bshubit project root, or an absolute path inside it.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 30000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('diagnose', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_symbols',
      description: 'List the top-level symbols (fn / let / const) of a bshubit .bs source through bin/bslsp.exe documentSymbol. Returns 1-based positions, useful for outlining a file without reading it.',
      parameters: {
        source: { type: 'string', required: true, description: 'A .bs source path relative to the bshubit project root, or an absolute path inside it.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 30000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('symbols', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_emit_c',
      description: 'Emit the C99 translation of a bshubit .bs source with bin/bshost.exe --emit-c -o <output>. Writes only inside the project root; default output is .temp/dsh-workbench/<name>.c. Returns the output path, byte size, and the first lines of the generated C.',
      parameters: {
        source: { type: 'string', required: true, description: 'A .bs source path relative to the bshubit project root, or an absolute path inside it.' },
        output: { type: 'string', description: 'Optional .c output path inside the project root. Defaults to .temp/dsh-workbench/<source-stem>.c.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 30000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('emit_c', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_hover',
      description: 'Ask bin/bslsp.exe for hover information at a 1-based line/column in a .bs source. Returns the symbol signature or markdown documentation.',
      parameters: {
        source: { type: 'string', required: true, description: 'A .bs source path relative to the bshubit project root, or an absolute path inside it.' },
        line: { type: 'number', required: true, description: '1-based line number.' },
        character: { type: 'number', required: true, description: '1-based column number.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 30000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('hover', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_definition',
      description: 'Resolve the definition of the symbol at a 1-based line/column in a .bs source through bin/bslsp.exe. Returns the target file, line and column.',
      parameters: {
        source: { type: 'string', required: true, description: 'A .bs source path relative to the bshubit project root, or an absolute path inside it.' },
        line: { type: 'number', required: true, description: '1-based line number.' },
        character: { type: 'number', required: true, description: '1-based column number.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 30000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('definition', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_test_list',
      description: 'List bshubit test cases from tests/cases, tests/L1-L3 and plans, marking which ones have an expected-output baseline.',
      parameters: {},
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        const result = await runAction('test_list', args, { signal: exec.signal })
        const lines = [`bs_test_list · ${result.tests.length} cases`]
        for (const test of result.tests) lines.push(`  ${test.name}${test.expected.length === 0 ? '  (no expected output)' : ''}`)
        return lines.join('\n')
      },
    }),
    defineTool({
      name: 'bs_test_errors',
      description: 'Run bshubit negative tests from tests/errors. Each .bs must produce the E-codes listed in its .codes file; returns per-case pass/fail and missing codes.',
      parameters: {
        name: { type: 'string', description: 'Optional single negative test name; omit to run every case in tests/errors.' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds per case (1000..600000, default 60000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('test_errors', args, { signal: exec.signal }))
      },
    }),
    defineTool({
      name: 'bs_repl',
      description: 'Compile and run a B source snippet in-process with bin/bshost.exe --jit --string. Returns exit code and bounded stdout/stderr; imports resolve from the project root.',
      parameters: {
        code: { type: 'string', required: true, description: 'B source text, for example "fn main() -> I32:\n    return 0".' },
        timeout_ms: { type: 'number', description: 'Optional timeout in milliseconds (1000..600000, default 60000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        return formatResult(await runAction('repl', args, { signal: exec.signal }))
      },
    }),
  ]

  return {
    root, bshost, bslsp, runAction, runTest, formatResult, toolDefinitions,
    listCaseEntries, runErrorCases, runString, maxBodyBytes: 64 * 1024,
  }
}

function sendJson(res, status, payload) {
  res.statusCode = status
  res.setHeader('content-type', 'application/json; charset=utf-8')
  res.setHeader('cache-control', 'no-store')
  res.end(JSON.stringify(payload))
}

async function readJsonBody(req, limit) {
  const chunks = []
  let size = 0
  for await (const chunk of req) {
    size += chunk.byteLength
    if (size > limit) {
      req.destroy()
      throw new Error('request body too large')
    }
    chunks.push(chunk)
  }
  try {
    return JSON.parse(Buffer.concat(chunks, size).toString('utf8'))
  } catch {
    throw new Error('request body must be JSON')
  }
}

export function apply(ctx, config = {}) {
  const fixedRoot = typeof config.projectRoot === 'string' && config.projectRoot.trim().length > 0 ? path.resolve(config.projectRoot) : ''
  const runtimes = new Map()
  const rtFor = (root) => {
    const key = path.resolve(root)
    let runtime = runtimes.get(key)
    if (!runtime) {
      runtime = createRuntime(config, key)
      runtimes.set(key, runtime)
    }
    return runtime
  }
  const rootOf = async (exec, sessionId) => {
    if (fixedRoot.length > 0) return fixedRoot
    const agent = exec?.agent ?? (typeof sessionId === 'string' && sessionId.length > 0 ? ctx.agents?.get?.(sessionId) : undefined)
    if (agent && ctx.workingDirectory?.ensure) {
      try { return path.resolve(await ctx.workingDirectory.ensure(agent, exec?.signal)) } catch { /* fall through to cwd */ }
    }
    return process.cwd()
  }
  const base = rtFor(fixedRoot.length > 0 ? fixedRoot : process.cwd())
  for (const tool of base.toolDefinitions) {
    const delegated = {
      ...tool,
      async execute(args, exec) {
        const runtime = rtFor(await rootOf(exec))
        const inner = runtime.toolDefinitions.find((item) => item.name === tool.name)
        return inner.execute(args, exec)
      },
    }
    ctx.effect(() => ctx.tools.register(delegated), `bshubit-workbench: ${tool.name}`)
  }

  ctx.inject(['webServer'], (webCtx) => {
    webCtx.effect(() => webCtx.webServer.register({
      kind: 'exact',
      auth: 'required',
      path: ROUTE,
      handler: async (req, res, peer) => {
        if (peer?.principal.kind !== 'owner') {
          sendJson(res, 403, { ok: false, error: 'owner access required' })
          return
        }
        if (req.method !== 'POST') {
          res.statusCode = 405
          res.setHeader('allow', 'POST')
          res.end()
          return
        }
        try {
          const body = await readJsonBody(req, 64 * 1024)
          if (typeof body !== 'object' || body === null) throw new Error('request body must be an object')
          const action = typeof body.action === 'string' ? body.action : ''
          if (!ACTIONS.has(action)) throw new Error(`action must be ${ACTION_HINT}`)
          const root = await rootOf(null, body.sessionId)
          const rt = rtFor(root)
          if (action === 'test_list') {
            sendJson(res, 200, await rt.runAction('test_list', {}, {}))
            return
          }
          if (action === 'test_errors') {
            sendJson(res, 200, await rt.runAction('test_errors', { name: body.name, timeout_ms: body.timeout_ms }, {}))
            return
          }
          if (action === 'repl') {
            sendJson(res, 200, await rt.runAction('repl', { code: body.code, timeout_ms: body.timeout_ms }, {}))
            return
          }
          if (action === 'test_run') {
            sendJson(res, 200, await rt.runAction('test_run', { name: body.name, timeout_ms: body.timeout_ms }, {}))
            return
          }
          if (typeof body.path !== 'string' || body.path.trim().length === 0) throw new Error('path is required')
          const result = await rt.runAction(action, {
            source: body.path,
            output: body.output,
            line: body.line,
            character: body.character,
          }, {})
          sendJson(res, 200, result)
        } catch (error) {
          sendJson(res, 400, { ok: false, error: messageOf(error) })
        }
      },
    }), `bshubit-workbench: POST ${ROUTE}`)
  })

  ctx.inject(['commands'], (commandCtx) => {
    commandCtx.effect(() => commandCtx.commands.register({
      name: 'bs',
      description: 'Check, compile, run, diagnose, symbolize or test bshubit B code',
      input: { hint: 'check|compile|run|diagnose|symbols|emit-c|test|test-errors|repl ...' },
      async handler(invocation) {
        const usage = 'Usage: /bs check|compile|run|diagnose|symbols|emit-c <file.bs> · test <name> · test-errors [name] · repl <code>'
        const match = /^\s*([a-z-]+)\s*([\s\S]*)$/.exec(invocation.rawInput ?? '')
        if (!match) return { kind: 'error', text: usage }
        try {
          const rt = rtFor(await rootOf({ agent: invocation.agent, signal: invocation.signal }))
          const name = match[1]
          const rest = match[2].trim()
          let result
          if (name === 'test') {
            if (rest.length === 0) return { kind: 'error', text: usage }
            result = await rt.runTest({ name: rest }, { signal: invocation.signal })
          } else if (name === 'test-errors') {
            result = await rt.runErrorCases(rest.length === 0 ? {} : { name: rest }, { signal: invocation.signal })
          } else if (name === 'repl') {
            if (rest.length === 0) return { kind: 'error', text: usage }
            result = await rt.runString({ code: rest }, { signal: invocation.signal })
          } else {
            if (rest.length === 0) return { kind: 'error', text: usage }
            const action = name === 'emit-c' ? 'emit_c' : name
            if (!ACTIONS.has(action)) return { kind: 'error', text: usage }
            result = await rt.runAction(action, { source: rest.replace(/^["']|["']$/g, '') }, { signal: invocation.signal })
          }
          return { kind: result.ok ? 'success' : 'error', text: rt.formatResult(result) }
        } catch (error) {
          return { kind: 'error', text: messageOf(error) }
        }
      },
    }), 'bshubit-workbench: /bs command')
  })
}
