/**
 * Code marker scanner — Host half.
 *
 * Scans a configured project tree for TODO/FIXME/HACK/XXX/NOTE/BUG/OPTIMIZE
 * comments, exposes one model tool and one owner-only HTTP route used by the
 * browser tab. Scanning is bounded by file count, file size, result count and
 * a wall-clock deadline.
 */
import { promises as fs } from 'node:fs'
import path from 'node:path'

// Keep the bundle dependency-free: DSH's loader does not resolve
// @deepseek-ai/dsh-tools from a linked workspace package. Build the same raw
// ToolDefinition shape that defineTool emits.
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

export const name = 'bshubit-marker-scan'
export const inject = ['tools', 'workingDirectory']

const ROUTE = '/api/bshubit/marker-scan'
const TAGS = ['TODO', 'FIXME', 'HACK', 'XXX', 'NOTE', 'BUG', 'OPTIMIZE']
const TAG_RE = new RegExp('\\b(' + TAGS.join('|') + ')\\b(?:\\s*\\(([^)\\r\\n]{1,60})\\))?\\s*:?\\s*(.*)$')
const EXTENSIONS = new Set([
  '.bs', '.c', '.h', '.cc', '.cpp', '.cxx', '.hpp', '.hh', '.m', '.mm',
  '.py', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx', '.vue', '.svelte',
  '.rs', '.go', '.java', '.kt', '.kts', '.cs', '.rb', '.php', '.swift',
  '.sh', '.bash', '.zsh', '.ps1', '.psm1', '.sql', '.proto', '.lua',
  '.ex', '.exs', '.ml', '.mli', '.hs', '.zig', '.nim', '.v', '.dart',
  '.scala', '.clj', '.cljs', '.el', '.vim', '.tex', '.gradle', '.cmake',
])
const IGNORE_DIRS = new Set([
  '.git', '.hg', '.svn', 'node_modules', 'bower_components', '.temp', 'tmp',
  '.cache', '.next', '.nuxt', 'dist', 'build', 'out', 'target', 'obj', 'bin',
  '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', '.venv',
  'venv', 'site-packages', 'vendor', 'third_party', 'third-party', 'attic',
  'resource', 'tcc', 'coverage', '.idea', '.vscode', '.gradle', '.terraform',
])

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

function splitList(value) {
  if (Array.isArray(value)) return value.filter((item) => typeof item === 'string').map((item) => item.trim()).filter(Boolean)
  if (typeof value === 'string') return value.split(',').map((item) => item.trim()).filter(Boolean)
  return []
}

function createRuntime(config = {}, resolveWorkspace = async () => process.cwd()) {
  const fixedRoot = typeof config.projectRoot === 'string' && config.projectRoot.trim().length > 0 ? path.resolve(config.projectRoot) : ''
  const maxFiles = clampInt(config.maxFiles, 20000, 100, 200000)
  const maxFileSize = clampInt(config.maxFileSize, 1048576, 1024, 16 * 1024 * 1024)
  const maxResults = clampInt(config.maxResults, 500, 10, 5000)
  const defaultTimeoutMs = clampInt(config.defaultTimeoutMs, 60000, 1000, 600000)

  async function rootOf(exec, sessionId) {
    if (fixedRoot.length > 0) return fixedRoot
    const value = await resolveWorkspace(exec, sessionId)
    return path.resolve(typeof value === 'string' && value.length > 0 ? value : process.cwd())
  }

  async function resolveRoot(input, root) {
    let candidate = root
    if (typeof input === 'string' && input.trim().length > 0) {
      candidate = path.isAbsolute(input) ? path.resolve(input) : path.resolve(root, input)
      if (!isInside(root, candidate)) throw new Error('root must stay inside the configured project root')
    }
    const st = await fs.stat(candidate).catch(() => undefined)
    if (!st || !st.isDirectory()) throw new Error(`root is not a directory: ${input ?? '.'}`)
    return candidate
  }

  async function collectFiles(base, options) {
    const deadline = options.deadline
    const include = (options.include ?? '').toLowerCase()
    const exclude = splitList(options.exclude).map((item) => item.toLowerCase())
    const files = []
    const stack = [base]
    let seen = 0
    let stopped = false
    while (stack.length > 0 && seen < options.maxFiles && Date.now() < deadline) {
      const directory = stack.pop()
      let entries
      try {
        entries = await fs.readdir(directory, { withFileTypes: true })
      } catch {
        continue
      }
      for (const entry of entries) {
        if (seen >= options.maxFiles || Date.now() >= deadline) { stopped = true; break }
        if (entry.isDirectory()) {
          if (IGNORE_DIRS.has(entry.name)) continue
          // Hidden directories are skipped unless the caller narrows by path, so
          // `/markers TODO .temp/...` can reach a hidden fixture while a bare
          // scan still avoids `.git` and other noise.
          if (entry.name.startsWith('.') && include.length === 0) continue
          stack.push(path.join(directory, entry.name))
          continue
        }
        if (!entry.isFile()) continue
        const extension = path.extname(entry.name).toLowerCase()
        if (!EXTENSIONS.has(extension)) continue
        const file = path.join(directory, entry.name)
        const relative = path.relative(base, file).split(path.sep).join('/')
        const lower = relative.toLowerCase()
        if (include.length > 0 && !lower.includes(include)) continue
        if (exclude.some((item) => lower.includes(item))) continue
        let info
        try { info = await fs.stat(file) } catch { continue }
        if (!info.isFile() || info.size > options.maxFileSize) continue
        files.push(file)
        seen += 1
      }
    }
    if (seen >= options.maxFiles || Date.now() >= deadline) stopped = true
    return { files, stopped }
  }

  async function scanMarkers(input = {}, root) {
    const started = Date.now()
    const base = await resolveRoot(input.root, root)
    const tags = splitList(input.tags).map((tag) => tag.toUpperCase()).filter((tag) => TAGS.includes(tag))
    const selected = tags.length > 0 ? tags : TAGS
    const limit = clampInt(input.max_results, maxResults, 1, 5000)
    const timeoutMs = clampInt(input.timeout_ms, defaultTimeoutMs, 1000, 600000)
    const collected = await collectFiles(base, {
      maxFiles,
      maxFileSize,
      include: typeof input.include === 'string' ? input.include : '',
      exclude: input.exclude,
      deadline: started + timeoutMs,
    })
    const markers = []
    const byTag = {}
    for (const tag of TAGS) byTag[tag] = 0
    let truncated = collected.stopped
    for (const file of collected.files) {
      if (markers.length >= limit) { truncated = true; break }
      if (Date.now() - started > timeoutMs) { truncated = true; break }
      let text
      try { text = await fs.readFile(file, 'utf8') } catch { continue }
      if (text.includes('\u0000')) continue
      const relative = path.relative(base, file).split(path.sep).join('/')
      const lines = text.split(/\r?\n/u)
      for (let index = 0; index < lines.length; index += 1) {
        const match = TAG_RE.exec(lines[index])
        if (!match) continue
        const tag = match[1]
        if (!selected.includes(tag)) continue
        byTag[tag] += 1
        markers.push({
          path: relative,
          line: index + 1,
          column: match.index + 1,
          tag,
          author: match[2] ?? '',
          text: match[3].trim(),
          snippet: lines[index].trim().slice(0, 200),
        })
        if (markers.length >= limit) { truncated = true; break }
      }
    }
    markers.sort((left, right) => left.path.localeCompare(right.path) || left.line - right.line)
    return {
      ok: true,
      root: base,
      files_scanned: collected.files.length,
      markers,
      total: markers.length,
      by_tag: byTag,
      truncated,
      elapsed_ms: Date.now() - started,
    }
  }

  function formatScan(scan, limit = 60) {
    const byTag = TAGS.filter((tag) => scan.by_tag[tag] > 0)
      .map((tag) => `${tag}=${scan.by_tag[tag]}`)
      .join(' ')
    const lines = [
      `scan_markers · ${scan.total} marker(s) · ${scan.files_scanned} file(s) · ${scan.elapsed_ms} ms`,
      `root: ${scan.root}`,
      byTag.length > 0 ? `tags: ${byTag}` : 'tags: (none)',
    ]
    if (scan.truncated) lines.push(`truncated: stopped at ${limit} results / ${maxFiles} files / deadline`)
    for (const marker of scan.markers.slice(0, limit)) {
      lines.push(`  ${marker.path}:${marker.line}:${marker.column}  ${marker.tag}${marker.author ? `(${marker.author})` : ''}  ${marker.text || marker.snippet}`)
    }
    if (scan.markers.length > limit) lines.push(`  ... ${scan.markers.length - limit} more (raise max_results)`)
    return lines.join('\n')
  }

  const toolDefinitions = [
    defineTool({
      name: 'scan_markers',
      description: 'Scan a project tree for TODO, FIXME, HACK, XXX, NOTE, BUG and OPTIMIZE comments. Returns the marker count by tag and the matching file:line entries, bounded by file count, size and result limits.',
      parameters: {
        root: { type: 'string', description: 'Optional subdirectory of the configured project root; defaults to the project root.' },
        tags: { type: 'array', items: { type: 'string' }, description: 'Optional tag filter, for example ["TODO","FIXME"]; defaults to every tag.' },
        include: { type: 'string', description: 'Optional case-insensitive path substring to include.' },
        exclude: { type: 'string', description: 'Optional comma-separated path substrings to exclude.' },
        max_results: { type: 'number', description: 'Maximum results to return (1..5000, default 500).' },
        timeout_ms: { type: 'number', description: 'Optional scan deadline in milliseconds (1000..600000, default 60000).' },
      },
      output: {
        schema: { type: 'string' },
        render: (_args, value) => [{ type: 'text', text: value }],
      },
      async execute(args, exec) {
        const scan = await scanMarkers(args, await rootOf(exec))
        return formatScan(scan, 60)
      },
    }),
  ]

  return { rootOf, scanMarkers, formatScan, toolDefinitions, maxBodyBytes: 64 * 1024 }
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
  const resolveWorkspace = async (exec, sessionId) => {
    const agent = exec?.agent ?? (typeof sessionId === 'string' && sessionId.length > 0 ? ctx.agents?.get?.(sessionId) : undefined)
    if (agent && ctx.workingDirectory?.ensure) {
      try { return await ctx.workingDirectory.ensure(agent, exec?.signal) } catch { /* fall through to cwd */ }
    }
    return process.cwd()
  }
  const rt = createRuntime(config, resolveWorkspace)
  for (const tool of rt.toolDefinitions) {
    ctx.effect(() => ctx.tools.register(tool), `bshubit-marker-scan: ${tool.name}`)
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
          const body = await readJsonBody(req, rt.maxBodyBytes)
          if (typeof body !== 'object' || body === null) throw new Error('request body must be an object')
          if (body.action !== 'scan') throw new Error('action must be scan')
          const root = await rt.rootOf(null, typeof body.sessionId === 'string' ? body.sessionId : undefined)
          const scan = await rt.scanMarkers({
            root: body.root,
            tags: body.tags,
            include: body.include,
            exclude: body.exclude,
            max_results: body.max_results,
            timeout_ms: body.timeout_ms,
          }, root)
          sendJson(res, 200, scan)
        } catch (error) {
          sendJson(res, 400, { ok: false, error: messageOf(error) })
        }
      },
    }), `bshubit-marker-scan: POST ${ROUTE}`)
  })

  ctx.inject(['commands'], (commandCtx) => {
    commandCtx.effect(() => commandCtx.commands.register({
      name: 'markers',
      description: 'Scan the project for TODO/FIXME/HACK/XXX/NOTE/BUG markers',
      input: { hint: '[tag] [path-substring]' },
      async handler(invocation) {
        const parts = String(invocation.rawInput ?? '').trim().split(/\s+/u).filter(Boolean)
        let tags
        let include
        if (parts.length > 0 && TAGS.includes(parts[0].toUpperCase())) tags = [parts.shift().toUpperCase()]
        if (parts.length > 0) include = parts.join(' ')
        try {
          const root = await rt.rootOf({ agent: invocation.agent, signal: invocation.signal })
          const scan = await rt.scanMarkers({ tags, include }, root)
          return { kind: scan.total > 0 ? 'success' : 'error', text: rt.formatScan(scan) }
        } catch (error) {
          return { kind: 'error', text: messageOf(error) }
        }
      },
    }), 'bshubit-marker-scan: /markers command')
  })
}
