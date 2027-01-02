/**
 * Artifact packer - Host half.
 *
 * Packages a workspace directory into a standard .zip archive or a native
 * bshubit self-extracting executable (BSFX v2 trailer). The SFX core
 * (sfxpack/sfxstub) comes from the bshubit repository; this plugin validates
 * inputs, applies bounded/atomic output handling and exposes tools, a route
 * and a /pack command.
 */
import { promises as fs } from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { spawn } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { createZip, parseZip } from './lib/zip.js'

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
    output: { schema: options.output.schema, render: options.output.render },
    async execute(args, exec) { return options.execute(args, exec) },
  }
}

export const name = 'bshubit-artifact-packer'
export const inject = ['tools', 'workingDirectory']

const ROUTE = '/api/bshubit/artifact-packer'
const ACTIONS = new Set(['pack', 'info'])
const DEFAULT_EXCLUDES = new Set(['.git', '.hg', '.svn', 'node_modules', '.temp', '.cache', '__pycache__', '.venv', 'venv', '.DS_Store', 'Thumbs.db'])
const SFX_MAGIC = 'BSSFX002'
const SFX_TRAILER_SIZE = 128
const SFX_DESC_MAX = 63
const SFX_ENTRY_MAX = 27
const PLUGIN_ROOT = path.dirname(fileURLToPath(import.meta.url))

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

function samePath(a, b) {
  const left = path.resolve(a)
  const right = path.resolve(b)
  return process.platform === 'win32' ? left.toLowerCase() === right.toLowerCase() : left === right
}

function messageOf(error) {
  return error instanceof Error ? error.message : String(error)
}

function sha256(buffer) {
  return crypto.createHash('sha256').update(buffer).digest('hex')
}

function relPosix(root, target) {
  return path.relative(root, target).split(path.sep).join('/')
}

function runProcess(exe, args, options = {}) {
  return new Promise((resolve) => {
    const started = Date.now()
    let child
    try {
      child = spawn(exe, args, { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, ...(options.env ?? {}) } })
    } catch (error) {
      resolve({ exit_code: -1, output: messageOf(error), timed_out: false, elapsed_ms: Date.now() - started })
      return
    }
    const out = []
    const err = []
    let bytes = 0
    let timedOut = false
    let settled = false
    const finish = (code) => {
      if (settled) return
      settled = true
      clearTimeout(timer)
      resolve({
        exit_code: timedOut ? 124 : (typeof code === 'number' ? code : 1),
        output: Buffer.concat(out).toString('utf8') + Buffer.concat(err).toString('utf8'),
        timed_out: timedOut,
        elapsed_ms: Date.now() - started,
      })
    }
    const terminate = () => {
      try {
        if (process.platform === 'win32' && child.pid) spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' }).unref()
        child.kill('SIGKILL')
      } catch { /* already gone */ }
    }
    const timer = setTimeout(() => { timedOut = true; terminate() }, Math.max(1000, options.timeoutMs ?? 120000))
    const append = (target) => (chunk) => {
      if (bytes >= 2 * 1024 * 1024) return
      bytes += chunk.length
      if (target === 'out') out.push(chunk); else err.push(chunk)
    }
    child.stdout.on('data', append('out'))
    child.stderr.on('data', append('err'))
    child.on('error', (error) => { err.push(Buffer.from(messageOf(error))); finish(-1) })
    child.on('close', (code) => finish(code))
  })
}

function parseSfxTrailer(buffer) {
  if (buffer.length < SFX_TRAILER_SIZE) return null
  const trailer = buffer.subarray(buffer.length - SFX_TRAILER_SIZE)
  if (trailer.toString('latin1', 0, 8) !== SFX_MAGIC) return null
  const version = trailer.readUInt16LE(8)
  const method = trailer.readUInt16LE(10)
  const payloadLength = Number(trailer.readBigUInt64LE(16))
  const crc = trailer.readUInt32LE(24)
  const descLength = Math.min(trailer.readUInt32LE(28), SFX_DESC_MAX)
  const entryLength = Math.min(trailer.readUInt32LE(96), SFX_ENTRY_MAX)
  if (!Number.isSafeInteger(payloadLength) || payloadLength < 0 || payloadLength > buffer.length - SFX_TRAILER_SIZE) return null
  return {
    version,
    method,
    payload_length: payloadLength,
    crc32: crc.toString(16).padStart(8, '0'),
    description: trailer.subarray(32, 32 + descLength).toString('utf8').replace(/\0+$/u, ''),
    entry: trailer.subarray(100, 100 + entryLength).toString('utf8').replace(/\0+$/u, ''),
    payload_offset: buffer.length - SFX_TRAILER_SIZE - payloadLength,
  }
}

function formatBytes(n) {
  const value = Number(n) || 0
  if (value >= 1048576) return `${(value / 1048576).toFixed(2)} MiB`
  if (value >= 1024) return `${(value / 1024).toFixed(1)} KiB`
  return `${value} B`
}

function packText(result) {
  const lines = [
    `artifact_pack · ${result.format} · ${result.source} → ${result.output}`,
    `size: ${result.size} bytes (${formatBytes(result.size)}) · entries: ${result.entry_count} · input: ${result.total_input_bytes} bytes`,
    `sha256: ${result.sha256}`,
    `elapsed: ${result.elapsed_ms} ms`,
  ]
  if (result.format === 'sfx') lines.push(`entry: ${result.entry}`)
  if (result.description) lines.push(`description: ${result.description}`)
  return lines.join('\n')
}

function infoText(result) {
  const lines = [
    `artifact_info · ${result.format} · ${result.path}`,
    `size: ${result.size} bytes (${formatBytes(result.size)}) · entries: ${result.total_entries} · uncompressed: ${result.total_uncompressed} bytes · compressed: ${result.total_compressed} bytes`,
    `sha256: ${result.sha256}`,
  ]
  if (result.sfx) {
    lines.push(`sfx: version=${result.sfx.version} method=${result.sfx.method} payload=${result.sfx.payload_length} bytes crc32=${result.sfx.crc32}`)
    lines.push(`entry: ${result.sfx.entry}`)
    if (result.sfx.description) lines.push(`description: ${result.sfx.description}`)
  }
  for (const entry of result.entries) lines.push(`  ${entry.size.toString().padStart(10)}  ${entry.method === 8 ? 'deflate' : 'store  '}  ${entry.name}`)
  if (result.truncated) lines.push(`truncated: showing ${result.entries.length} of ${result.total_entries} entries`)
  return lines.join('\n')
}

function createRuntime(config = {}, resolveWorkspace = async () => process.cwd()) {
  const fixedRoot = typeof config.projectRoot === 'string' && config.projectRoot.trim().length > 0 ? path.resolve(config.projectRoot) : ''
  const maxFileBytes = clampInt(config.maxFileBytes, 64 * 1024 * 1024, 64 * 1024, 256 * 1024 * 1024)
  const maxTotalBytes = clampInt(config.maxTotalBytes, 128 * 1024 * 1024, 1024 * 1024, 512 * 1024 * 1024)
  const maxEntries = clampInt(config.maxEntries, 2000, 10, 10000)
  const maxDepth = clampInt(config.maxDepth, 32, 1, 64)
  const defaultTimeout = clampInt(config.timeoutMs, 120000, 5000, 600000)
  const bshubitRoot = typeof config.bshubitRoot === 'string' && config.bshubitRoot.trim().length > 0 ? path.resolve(config.bshubitRoot) : ''
  const winTools = path.join(PLUGIN_ROOT, 'tools', 'win32')
  const sfxPack = typeof config.sfxPack === 'string' && config.sfxPack.trim().length > 0
    ? config.sfxPack
    : bshubitRoot ? path.join(bshubitRoot, 'bin', process.platform === 'win32' ? 'sfxpack.exe' : 'sfxpack') : process.platform === 'win32' ? path.join(winTools, 'sfxpack.exe') : ''
  const sfxStub = typeof config.sfxStub === 'string' && config.sfxStub.trim().length > 0
    ? config.sfxStub
    : bshubitRoot ? path.join(bshubitRoot, 'bin', process.platform === 'win32' ? 'sfxstub.exe' : 'sfxstub') : process.platform === 'win32' ? path.join(winTools, 'sfxstub.exe') : ''

  async function rootOf(exec, sessionId) {
    const value = fixedRoot.length > 0
      ? fixedRoot
      : await resolveWorkspace(exec, sessionId)
    const resolved = typeof value === 'string' && value.length > 0 ? path.resolve(value) : process.cwd()
    return await fs.realpath(resolved).catch(() => resolved)
  }

  async function resolvePath(input, root, options = {}) {
    if (typeof input !== 'string' || input.trim().length === 0) throw new Error(`${options.label ?? 'path'} is required`)
    const candidate = path.isAbsolute(input) ? path.resolve(input) : path.resolve(root, input)
    if (!isInside(root, candidate)) throw new Error(`${options.label ?? 'path'} must stay inside the configured project root`)
    const real = await fs.realpath(candidate).catch(() => { throw new Error(`${options.label ?? 'path'} not found under the project root: ${input}`) })
    const realRoot = await fs.realpath(root).catch(() => root)
    if (!isInside(realRoot, real)) throw new Error(`${options.label ?? 'path'} resolves outside the configured project root`)
    const info = await fs.stat(real).catch(() => undefined)
    if (!info) throw new Error(`${options.label ?? 'path'} not found: ${input}`)
    if (options.kind === 'directory' && !info.isDirectory()) throw new Error(`${options.label ?? 'path'} is not a directory: ${input}`)
    if (options.kind === 'file' && !info.isFile()) throw new Error(`${options.label ?? 'path'} is not a file: ${input}`)
    return { file: real, display: relPosix(root, real) || '.', size: info.size }
  }

  async function ensureWritableInside(root, target) {
    if (!isInside(root, target)) throw new Error('output must stay inside the configured project root')
    let ancestor = path.dirname(target)
    while (!(await fs.stat(ancestor).catch(() => undefined))) {
      const next = path.dirname(ancestor)
      if (next === ancestor) break
      ancestor = next
    }
    const realRoot = await fs.realpath(root).catch(() => root)
    const realAncestor = await fs.realpath(ancestor).catch(() => ancestor)
    if (!isInside(realRoot, realAncestor)) throw new Error('output directory resolves outside the configured project root')
    const existing = await fs.stat(target).catch(() => undefined)
    if (existing?.isDirectory()) throw new Error('output path is an existing directory')
    if (existing) {
      const realTarget = await fs.realpath(target).catch(() => target)
      if (!isInside(realRoot, realTarget)) throw new Error('output path resolves outside the configured project root')
    }
  }

  function parseExcludes(input) {
    const excludes = new Set(DEFAULT_EXCLUDES)
    if (typeof input === 'string' && input.trim().length > 0) {
      for (const raw of input.split(',')) {
        const value = raw.trim().replace(/\\/gu, '/').replace(/^\/+|\/+$/gu, '')
        if (value.length > 0) excludes.add(value)
      }
    }
    return excludes
  }

  async function collectFiles(sourceDir, root, excludeSet, outputAbs, options = {}) {
    const files = []
    let total = 0
    const stack = [{ dir: sourceDir, rel: '', depth: 0 }]
    while (stack.length > 0) {
      const current = stack.pop()
      let entries
      try { entries = await fs.readdir(current.dir, { withFileTypes: true }) } catch (error) { throw new Error(`cannot read source directory ${current.rel || '.'}: ${messageOf(error)}`) }
      entries.sort((a, b) => a.name.localeCompare(b.name))
      for (const entry of entries) {
        const rel = current.rel ? `${current.rel}/${entry.name}` : entry.name
        if (excludeSet.has(entry.name) || excludeSet.has(rel) || entry.name.startsWith('.artifact-packer-stage-')) continue
        if (entry.isSymbolicLink()) continue
        const abs = path.join(current.dir, entry.name)
        if (outputAbs && samePath(abs, outputAbs)) continue
        if (entry.isDirectory()) {
          if (current.depth + 1 > maxDepth) throw new Error(`source directory exceeds maxDepth ${maxDepth}`)
          stack.push({ dir: abs, rel, depth: current.depth + 1 })
          continue
        }
        if (!entry.isFile()) continue
        const info = await fs.stat(abs).catch(() => undefined)
        if (!info?.isFile()) continue
        if (info.size > maxFileBytes) throw new Error(`file exceeds maxFileBytes (${info.size} > ${maxFileBytes}): ${rel}`)
        if (options.maxEntries && files.length >= options.maxEntries) throw new Error(`source has more than ${options.maxEntries} files`)
        total += info.size
        if (total > maxTotalBytes) throw new Error(`source exceeds maxTotalBytes (${maxTotalBytes} bytes)`)
        files.push({ name: rel, absPath: abs, size: info.size, mtime: info.mtime })
      }
    }
    return { files, total }
  }

  async function resolveOutput(input, root, format, sourceDir, sourceDisplay) {
    let raw = typeof input.output === 'string' && input.output.trim().length > 0 ? input.output.trim() : ''
    if (raw.length === 0) {
      const ext = format === 'sfx' ? '.exe' : '.zip'
      if (sourceDisplay === '.') raw = `artifact${ext}`
      else {
        const parent = path.dirname(sourceDir)
        const relParent = relPosix(root, parent)
        raw = `${relParent === '' ? '' : `${relParent}/`}${path.basename(sourceDir)}${ext}`
      }
    }
    const target = path.isAbsolute(raw) ? path.resolve(raw) : path.resolve(root, raw)
    if (!isInside(root, target)) throw new Error('output must stay inside the configured project root')
    if (samePath(target, sourceDir)) throw new Error('output must not be the input directory')
    await ensureWritableInside(root, target)
    const extension = path.extname(target).toLowerCase()
    if (format === 'zip' && extension !== '.zip') throw new Error('ZIP output must use a .zip filename')
    if (format === 'sfx' && extension !== '.exe' && extension !== '.sfx') throw new Error('SFX output must use a .exe (or .sfx) filename')
    return { target, display: relPosix(root, target), exists: Boolean(await fs.stat(target).catch(() => undefined)) }
  }

  async function writeAtomic(target, overwrite, writer) {
    const directory = path.dirname(target)
    const base = path.basename(target)
    await fs.mkdir(directory, { recursive: true })
    const temp = path.join(directory, `.${base}.tmp-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2)}`)
    let backup = ''
    try {
      await writer(temp)
      const existing = await fs.stat(target).catch(() => undefined)
      if (existing && !overwrite) throw new Error(`output already exists: ${path.basename(target)} (set overwrite=true)`)
      if (existing) {
        backup = path.join(directory, `.${base}.bak-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2)}`)
        await fs.rename(target, backup)
      }
      try {
        await fs.rename(temp, target)
      } catch (error) {
        if (backup) {
          await fs.rm(target, { force: true }).catch(() => {})
          await fs.rename(backup, target).catch(() => {})
          backup = ''
        }
        throw error
      }
      if (backup) {
        await fs.rm(backup, { force: true, recursive: true }).catch(() => {})
        backup = ''
      }
    } finally {
      await fs.rm(temp, { force: true, recursive: true }).catch(() => {})
      if (backup) {
        const hasTarget = await fs.stat(target).catch(() => undefined)
        if (!hasTarget) await fs.rename(backup, target).catch(() => {})
      }
    }
  }

  async function packOf(input = {}, root) {
    const started = Date.now()
    const format = typeof input.format === 'string' && input.format.length > 0 ? input.format.toLowerCase() : 'zip'
    if (format !== 'zip' && format !== 'sfx') throw new Error('format must be zip or sfx')
    const source = await resolvePath(input.path, root, { label: 'path', kind: 'directory' })
    const output = await resolveOutput(input, root, format, source.file, source.display)
    const overwrite = input.overwrite === true
    if (output.exists && !overwrite) throw new Error(`output already exists: ${output.display} (set overwrite=true)`)
    const excludeSet = parseExcludes(input.exclude)
    const collected = await collectFiles(source.file, root, excludeSet, output.target)
    const { files, total } = collected
    let entry = ''
    let description = ''
    if (format === 'sfx') {
      entry = typeof input.entry === 'string' ? input.entry.trim().replace(/\\/gu, '/') : ''
      if (!entry) throw new Error('entry is required for SFX packages (relative path of the file to run after extraction)')
      if (entry.startsWith('/') || /^[A-Za-z]:/u.test(entry) || entry.split('/').some((part) => part === '..' || part === '' || part === '.')) throw new Error('entry must be a safe relative file path')
      if (Buffer.byteLength(entry, 'utf8') > SFX_ENTRY_MAX) throw new Error(`entry path is too long (${Buffer.byteLength(entry, 'utf8')} > ${SFX_ENTRY_MAX} UTF-8 bytes)`)
      if (!files.some((file) => file.name === entry)) throw new Error(`entry is not a packed file: ${entry}`)
      description = typeof input.description === 'string' ? input.description.trim() : ''
      if (Buffer.byteLength(description, 'utf8') > SFX_DESC_MAX) throw new Error(`description is too long (${Buffer.byteLength(description, 'utf8')} > ${SFX_DESC_MAX} UTF-8 bytes)`)
      if (!sfxPack || !sfxStub) throw new Error('SFX mode currently ships Windows tools only; configure sfxPack/sfxStub for this platform')
      for (const toolPath of [sfxPack, sfxStub]) {
        if (!(await fs.stat(toolPath).then((info) => info.isFile()).catch(() => false))) throw new Error(`SFX tool not found: ${toolPath}`)
      }
    }
    let size = 0
    let outputHash = ''
    if (format === 'zip') {
      const archiveFiles = []
      for (const file of files) archiveFiles.push({ name: file.name, data: await fs.readFile(file.absPath), mtime: file.mtime })
      const zip = createZip(archiveFiles)
      await writeAtomic(output.target, overwrite, async (temp) => { await fs.writeFile(temp, zip) })
      size = zip.length
      outputHash = sha256(zip)
    } else {
      const stage = await fs.mkdtemp(path.join(root, '.artifact-packer-stage-'))
      try {
        for (const file of files) {
          const dst = path.join(stage, ...file.name.split('/'))
          await fs.mkdir(path.dirname(dst), { recursive: true })
          await fs.copyFile(file.absPath, dst)
        }
        const timeoutMs = clampInt(input.timeout_ms, defaultTimeout, 5000, 600000)
        await writeAtomic(output.target, overwrite, async (temp) => {
          const run = await runProcess(sfxPack, [sfxStub, stage, temp, entry, description], { timeoutMs })
          if (run.exit_code !== 0) throw new Error(`sfxpack failed (exit ${run.exit_code}): ${run.output.trim().slice(0, 400) || 'no output'}`)
          const tempBuffer = await fs.readFile(temp)
          if (!parseSfxTrailer(tempBuffer)) throw new Error('sfxpack produced a file without a valid BSFX trailer')
        })
      } finally {
        await fs.rm(stage, { recursive: true, force: true }).catch(() => {})
      }
      const outBuffer = await fs.readFile(output.target)
      size = outBuffer.length
      outputHash = sha256(outBuffer)
    }
    return {
      ok: true,
      format,
      source: source.display,
      output: output.display,
      size,
      sha256: outputHash,
      entry_count: files.length,
      total_input_bytes: total,
      entry,
      description,
      elapsed_ms: Date.now() - started,
    }
  }

  async function infoOf(input = {}, root) {
    const started = Date.now()
    const file = await resolvePath(input.path, root, { label: 'path', kind: 'file' })
    const maxInfoBytes = 512 * 1024 * 1024
    if (file.size > maxInfoBytes) throw new Error(`package is too large to inspect (${file.size} > ${maxInfoBytes} bytes)`)
    const buffer = await fs.readFile(file.file)
    const limit = clampInt(input.limit, 200, 1, 2000)
    let format = 'zip'
    let payload = buffer
    let sfx = null
    const trailer = parseSfxTrailer(buffer)
    if (trailer) {
      format = 'sfx'
      sfx = { version: trailer.version, method: trailer.method, payload_length: trailer.payload_length, crc32: trailer.crc32, description: trailer.description, entry: trailer.entry, payload_offset: trailer.payload_offset }
      payload = buffer.subarray(trailer.payload_offset, trailer.payload_offset + trailer.payload_length)
    }
    let zip
    try { zip = parseZip(payload, { limit }) } catch (error) {
      if (format === 'sfx') throw new Error(`invalid SFX payload ZIP: ${messageOf(error)}`)
      throw new Error(`not a ZIP archive (${messageOf(error)})`)
    }
    return {
      ok: true,
      path: file.display,
      format,
      size: file.size,
      sha256: sha256(buffer),
      total_entries: zip.total_entries,
      total_uncompressed: zip.total_uncompressed,
      total_compressed: zip.total_compressed,
      truncated: zip.truncated,
      entries: zip.entries,
      sfx,
      elapsed_ms: Date.now() - started,
    }
  }

  const toolDefinitions = [
    defineTool({
      name: 'artifact_pack',
      description: 'Package a workspace directory into a .zip archive or a self-extracting executable. For format=sfx the directory is embedded as a ZIP payload in a bshubit BSFX v2 stub; entry must name a directly executable file inside it. Writes only inside the workspace; does not run the payload. Atomic output; existing output is rejected unless overwrite=true. Default excludes: .git, .hg, .svn, node_modules, .temp, .cache, __pycache__, .venv, venv, .DS_Store, Thumbs.db.',
      parameters: {
        path: { type: 'string', required: true, description: 'Source directory relative to the workspace (for example "dist/site" or "."). Read-only input.' },
        output: { type: 'string', description: 'Output file relative to the workspace. Default: a sibling of the source directory with .zip/.exe extension (artifact.zip when packing the workspace root).' },
        format: { type: 'string', description: 'Output format: "zip" (default) or "sfx" (self-extracting executable; Windows tools bundled).' },
        entry: { type: 'string', description: 'For format=sfx: relative path of the executable to run after extraction (example "hello.exe"). Maximum 27 UTF-8 bytes (BSFX trailer limit).' },
        description: { type: 'string', description: 'Optional SFX trailer description (maximum 63 UTF-8 bytes), visible without unpacking via --bsfx-info.' },
        exclude: { type: 'string', description: 'Optional comma-separated additional file/directory names or relative paths to skip.' },
        overwrite: { type: 'boolean', description: 'Overwrite an existing output file (default false).' },
        timeout_ms: { type: 'number', description: 'Optional sfxpack timeout in milliseconds (5000..600000, default 120000).' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) { return packText(await packOf(args, await rootOf(exec))) },
    }),
    defineTool({
      name: 'artifact_info',
      description: 'Inspect an artifact .zip or bshubit BSFX self-extracting executable inside the workspace. Returns format, size, SHA-256, entry list and (for SFX) version, payload length, CRC32, entry and description from the 128-byte trailer. Read-only.',
      parameters: {
        path: { type: 'string', required: true, description: 'Archive or SFX file relative to the workspace.' },
        limit: { type: 'number', description: 'Maximum entry rows to return (1..2000, default 200).' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) { return infoText(await infoOf(args, await rootOf(exec))) },
    }),
  ]

  return {
    rootOf, packOf, infoOf, packText, infoText, toolDefinitions,
    maxBodyBytes: 64 * 1024, maxFileBytes, maxTotalBytes, maxEntries, maxDepth,
  }
}

export const __test = { createRuntime, parseSfxTrailer }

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
    if (size > limit) { req.destroy(); throw new Error('request body too large') }
    chunks.push(chunk)
  }
  try { return JSON.parse(Buffer.concat(chunks, size).toString('utf8')) } catch { throw new Error('request body must be JSON') }
}

export function apply(ctx, config = {}) {
  const resolveWorkspace = async (exec, sessionId) => {
    const agent = exec?.agent ?? (typeof sessionId === 'string' && sessionId.length > 0 ? ctx.agents?.get?.(sessionId) : undefined)
    if (!agent) throw new Error('workspace is unavailable for this session')
    if (!ctx.workingDirectory?.ensure) throw new Error('workingDirectory service is unavailable')
    try { return await ctx.workingDirectory.ensure(agent, exec?.signal) } catch (error) {
      throw new Error(`cannot resolve workspace: ${messageOf(error)}`)
    }
  }
  const rt = createRuntime(config, resolveWorkspace)
  for (const tool of rt.toolDefinitions) {
    ctx.effect(() => ctx.tools.register(tool), `bshubit-artifact-packer: ${tool.name}`)
  }

  ctx.inject(['webServer'], (webCtx) => {
    webCtx.effect(() => webCtx.webServer.register({
      kind: 'exact',
      auth: 'required',
      path: ROUTE,
      handler: async (req, res, peer) => {
        if (peer?.principal.kind !== 'owner') { sendJson(res, 403, { ok: false, error: 'owner access required' }); return }
        if (req.method !== 'POST') { res.statusCode = 405; res.setHeader('allow', 'POST'); res.end(); return }
        try {
          const body = await readJsonBody(req, rt.maxBodyBytes)
          if (typeof body !== 'object' || body === null) throw new Error('request body must be an object')
          const action = typeof body.action === 'string' ? body.action : ''
          if (!ACTIONS.has(action)) throw new Error('action must be pack or info')
          const root = await rt.rootOf(null, typeof body.sessionId === 'string' ? body.sessionId : undefined)
          const result = action === 'pack'
            ? await rt.packOf({ path: body.path, output: body.output, format: body.format, entry: body.entry, description: body.description, exclude: body.exclude, overwrite: body.overwrite, timeout_ms: body.timeout_ms }, root)
            : await rt.infoOf({ path: body.path, limit: body.limit }, root)
          sendJson(res, 200, result)
        } catch (error) {
          sendJson(res, 400, { ok: false, error: messageOf(error) })
        }
      },
    }), `bshubit-artifact-packer: POST ${ROUTE}`)
  })

  ctx.inject(['commands'], (commandCtx) => {
    commandCtx.effect(() => commandCtx.commands.register({
      name: 'pack',
      description: 'Package a workspace directory as a .zip archive or a self-extracting executable: /pack zip <dir> [output] · /pack sfx <dir> <entry> [output] · /pack info <file>',
      input: { hint: 'zip <dir> [output] · sfx <dir> <entry> [output] · info <file>' },
      async handler(invocation) {
        const usage = 'Usage: /pack zip <dir> [output] · /pack sfx <dir> <entry> [output] · /pack info <file>'
        const match = /^\s*([a-z]+)\s*([\s\S]*)$/u.exec(invocation.rawInput ?? '')
        if (!match) return { kind: 'error', text: usage }
        const action = match[1]
        const parts = match[2].trim().split(/\s+/u).filter(Boolean)
        try {
          const root = await rt.rootOf({ agent: invocation.agent, signal: invocation.signal })
          if (action === 'info') {
            if (parts.length !== 1) return { kind: 'error', text: usage }
            return { kind: 'success', text: rt.infoText(await rt.infoOf({ path: parts[0] }, root)) }
          }
          if (action !== 'zip' && action !== 'sfx') return { kind: 'error', text: usage }
          if (action === 'zip' && (parts.length < 1 || parts.length > 2)) return { kind: 'error', text: usage }
          if (action === 'sfx' && (parts.length < 2 || parts.length > 3)) return { kind: 'error', text: usage }
          const result = await rt.packOf({ path: parts[0], format: action, entry: action === 'sfx' ? parts[1] : undefined, output: action === 'sfx' ? parts[2] : parts[1] }, root)
          return { kind: 'success', text: rt.packText(result) }
        } catch (error) {
          return { kind: 'error', text: messageOf(error) }
        }
      },
    }), 'bshubit-artifact-packer: /pack command')
  })
}
