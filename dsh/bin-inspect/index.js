/**
 * Binary inspector — Host half.
 *
 * Read-only PE/ELF/Mach-O parser over a configured project root, exposed as
 * model tools, an owner-only HTTP route for the browser viewer, and a /bin
 * command. Nothing is executed; files are read once and parsed in memory.
 */
import { promises as fs } from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { spawn } from 'node:child_process'
import { parseBuffer, extractStrings, hexdump, decodePeResource } from './lib/formats.js'
import { renderSections, renderEntropy, renderImageResource } from './lib/render.js'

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

export const name = 'bshubit-bin-inspect'
export const inject = ['tools', 'workingDirectory']

const ROUTE = '/api/bshubit/bin-inspect'
const ACTIONS = new Set(['scan', 'info', 'sections', 'symbols', 'deps', 'strings', 'hexdump', 'resources', 'render', 'disasm', 'verify'])
const ACTION_HINT = 'scan, info, sections, symbols, deps, strings, hexdump, resources, render, disasm, or verify'
const IGNORE_DIRS = new Set([
  '.git', '.hg', '.svn', 'node_modules', 'bower_components', '.temp', 'tmp', '.cache',
  '.next', '.nuxt', 'dist', 'build', 'out', 'target', 'obj', '__pycache__', '.pytest_cache',
  '.mypy_cache', '.venv', 'venv', 'site-packages', 'vendor', 'third_party', 'coverage',
  '.idea', '.vscode', '.gradle', '.terraform',
])
const EXEC_EXTENSIONS = new Set(['.exe', '.dll', '.sys', '.scr', '.ocx', '.cpl', '.mui', '.elf', '.so', '.dylib', '.o', '.obj', '.lib', '.a', '.bin', '.ko'])
const COFF_HEAD_MACHINES = new Set([0x014c, 0x8664, 0x01c0, 0x01c4, 0xaa64, 0x0200])
const COFF_EXTENSIONS = new Set(['.obj', '.o', '.coff'])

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

function runProcess(exe, args, options = {}) {
  return new Promise((resolve) => {
    const started = Date.now()
    let child
    try {
      child = spawn(exe, args, { windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, ...(options.env ?? {}) } })
    } catch (error) {
      resolve({ exit_code: -1, output: messageOf(error), stdout: '', stderr: messageOf(error), timed_out: false, stopped: false, elapsed_ms: Date.now() - started })
      return
    }
    const outChunks = []
    const errChunks = []
    let outBytes = 0
    let errBytes = 0
    let stdout = ''
    let stderr = ''
    let lines = 0
    let timedOut = false
    let stopped = false
    let settled = false
    const finish = (code) => {
      if (settled) return
      settled = true
      clearTimeout(timer)
      stdout = Buffer.concat(outChunks).toString('utf8')
      stderr = Buffer.concat(errChunks).toString('utf8')
      resolve({ exit_code: timedOut ? 124 : stopped ? 0 : (typeof code === 'number' ? code : 1), output: stdout + stderr, stdout, stderr, timed_out: timedOut, stopped, elapsed_ms: Date.now() - started })
    }
    const terminate = () => {
      try {
        if (process.platform === 'win32' && child.pid) spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' }).unref()
        child.kill('SIGKILL')
      } catch { /* already gone */ }
    }
    const timer = setTimeout(() => {
      timedOut = true
      terminate()
    }, Math.max(1000, options.timeoutMs ?? 30000))
    const append = (target) => (chunk) => {
      const total = outBytes + errBytes
      if (total >= 4 * 1024 * 1024) return
      if (target === 'out') { outChunks.push(chunk); outBytes += chunk.length } else { errChunks.push(chunk); errBytes += chunk.length }
      if (target === 'out' && options.stopAfterLines) {
        for (const byte of chunk) if (byte === 0x0a) lines += 1
        if (lines >= options.stopAfterLines && !stopped) {
          stopped = true
          terminate()
        }
      }
    }
    child.stdout.on('data', append('out'))
    child.stderr.on('data', append('err'))
    child.on('error', (error) => { errChunks.push(Buffer.from(messageOf(error))); finish(-1) })
    child.on('close', (code) => finish(code))
  })
}

function hx(value) {
  return typeof value === 'number' && Number.isFinite(value) ? `0x${value.toString(16)}` : String(value ?? '')
}

const SCAN_MACHINES = new Map([
  [0x014c, 'x86'], [0x8664, 'x64'], [0x01c0, 'arm'], [0x01c4, 'armnt'], [0xaa64, 'arm64'], [0x0200, 'ia64'],
])
const ELF_MACHINES = new Map([
  [3, 'x86'], [62, 'x86-64'], [40, 'arm'], [183, 'aarch64'], [8, 'mips'], [20, 'ppc'], [21, 'ppc64'],
  [243, 'riscv'], [258, 'loongarch'],
])
const ELF_KINDS = new Map([[1, 'object'], [2, 'executable'], [3, 'shared'], [4, 'core']])
const MACHO_CPUS = new Map([
  [7, 'x86'], [0x01000007, 'x86-64'], [12, 'arm'], [0x0100000c, 'arm64'], [18, 'ppc'], [0x01000012, 'ppc64'],
])
const MACHO_KINDS = new Map([
  [1, 'object'], [2, 'executable'], [4, 'core'], [6, 'dylib'], [8, 'bundle'], [10, 'dsym'], [11, 'kext'],
])

function read16(buf, offset, little) {
  if (offset + 2 > buf.length) return 0
  return little ? buf.readUInt16LE(offset) : buf.readUInt16BE(offset)
}

function read32(buf, offset, little) {
  if (offset + 4 > buf.length) return 0
  return little ? buf.readUInt32LE(offset) : buf.readUInt32BE(offset)
}

function probeResult(format, family, fields = {}) {
  return {
    format, family, bits: 0, endian: '', machine: 0, machine_name: '', kind: '', status: 'ok', ...fields,
  }
}

async function readAt(handle, position, length, size) {
  if (position < 0 || position + length > size) return null
  const buffer = Buffer.alloc(length)
  const { bytesRead } = await handle.read(buffer, 0, length, position)
  return bytesRead === length ? buffer : null
}

async function probeBinary(handle, head, extension, size) {
  if (head.length >= 2 && head[0] === 0x4d && head[1] === 0x5a) {
    if (size < 0x40 || head.length < 0x40) return probeResult('PE', 'pe', { endian: 'LE', status: 'truncated' })
    const lfanew = head.readUInt32LE(0x3c)
    if (lfanew < 4) return probeResult('PE', 'pe', { endian: 'LE', status: 'invalid' })
    if (lfanew + 26 > size) return probeResult('PE', 'pe', { endian: 'LE', status: 'truncated' })
    const pe = await readAt(handle, lfanew, 26, size)
    if (!pe) return probeResult('PE', 'pe', { endian: 'LE', status: 'truncated' })
    if (pe.toString('latin1', 0, 4) !== 'PE\0\0') return probeResult('PE', 'pe', { endian: 'LE', status: 'invalid' })
    const machine = pe.readUInt16LE(4)
    const characteristics = pe.readUInt16LE(22)
    const optionalMagic = pe.readUInt16LE(24)
    const bits = optionalMagic === 0x10b ? 32 : optionalMagic === 0x20b ? 64 : 0
    const kind = (characteristics & 0x2000) !== 0 ? 'library' : (characteristics & 0x0002) !== 0 ? 'executable' : 'object'
    return probeResult('PE', 'pe', {
      bits, endian: 'LE', machine, machine_name: SCAN_MACHINES.get(machine) ?? `0x${machine.toString(16)}`, kind,
      status: bits === 0 ? 'invalid' : 'ok',
    })
  }
  if (head.length >= 4 && head[0] === 0x7f && head[1] === 0x45 && head[2] === 0x4c && head[3] === 0x46) {
    const klass = head.length >= 5 ? head[4] : 0
    const data = head.length >= 6 ? head[5] : 0
    const bits = klass === 1 ? 32 : klass === 2 ? 64 : 0
    const endian = data === 1 ? 'LE' : data === 2 ? 'BE' : ''
    if (size < 20 || head.length < 20) return probeResult('ELF', 'elf', { bits, endian, status: 'truncated' })
    if (bits === 0 || endian === '' || head[6] !== 1) return probeResult('ELF', 'elf', { bits, endian, status: 'invalid' })
    const little = endian === 'LE'
    const type = read16(head, 16, little)
    const machine = read16(head, 18, little)
    const headerSize = bits === 64 ? 64 : 52
    return probeResult('ELF', 'elf', {
      bits, endian, machine, machine_name: ELF_MACHINES.get(machine) ?? `0x${machine.toString(16)}`,
      kind: ELF_KINDS.get(type) ?? (type ? `type-${type}` : ''), status: size < headerSize ? 'truncated' : 'ok',
    })
  }
  if (head.length >= 8 && head.toString('ascii', 0, 8) === '!<arch>\n') {
    return probeResult('Archive', 'archive', { endian: 'LE', kind: 'archive' })
  }
  if (head.length >= 4) {
    const magic = head.readUInt32BE(0)
    const machoMagic = new Map([
      [0xfeedface, { bits: 32, endian: 'BE' }], [0xcefaedfe, { bits: 32, endian: 'LE' }],
      [0xfeedfacf, { bits: 64, endian: 'BE' }], [0xcffaedfe, { bits: 64, endian: 'LE' }],
    ])
    const macho = machoMagic.get(magic)
    if (macho) {
      const little = macho.endian === 'LE'
      const base = { bits: macho.bits, endian: macho.endian }
      const headerSize = macho.bits === 64 ? 32 : 28
      if (head.length < 16 || size < 16) return probeResult('Mach-O', 'macho', { ...base, status: 'truncated' })
      const cpu = read32(head, 4, little)
      const filetype = read32(head, 12, little)
      return probeResult('Mach-O', 'macho', {
        ...base, machine: cpu, machine_name: MACHO_CPUS.get(cpu) ?? `0x${cpu.toString(16)}`,
        kind: MACHO_KINDS.get(filetype) ?? (filetype ? `type-${filetype}` : ''),
        status: size < headerSize ? 'truncated' : 'ok',
      })
    }
    const fat = new Map([
      [0xcafebabe, { bits: 0, endian: 'BE', stride: 20 }], [0xbebafeca, { bits: 0, endian: 'LE', stride: 20 }],
      [0xcafebabf, { bits: 0, endian: 'BE', stride: 32 }], [0xbfbafeca, { bits: 0, endian: 'LE', stride: 32 }],
    ]).get(magic)
    if (fat) {
      if (size < 8 || head.length < 8) return probeResult('Mach-O fat', 'macho-fat', { endian: fat.endian, kind: 'universal', status: 'truncated' })
      const count = read32(head, 4, fat.endian === 'LE')
      if (count === 0 || count > 64) return probeResult('Mach-O fat', 'macho-fat', { endian: fat.endian, kind: 'universal', status: 'invalid' })
      const tableSize = 8 + count * fat.stride
      return probeResult('Mach-O fat', 'macho-fat', {
        endian: fat.endian, kind: 'universal', architectures: count, machine_name: 'universal',
        status: size < tableSize ? 'truncated' : 'ok',
      })
    }
  }
  if (head.length >= 20 && COFF_EXTENSIONS.has(extension)) {
    const machine = head.readUInt16LE(0)
    const sections = head.readUInt16LE(2)
    if (COFF_HEAD_MACHINES.has(machine)) {
      const bits = machine === 0x014c || machine === 0x01c0 || machine === 0x01c4 ? 32 : 64
      return probeResult('COFF', 'coff', {
        bits, endian: 'LE', machine, machine_name: SCAN_MACHINES.get(machine) ?? `0x${machine.toString(16)}`, kind: 'object',
        status: sections > 0 && sections <= 96 ? 'ok' : 'invalid',
      })
    }
  } else if (head.length >= 2 && COFF_EXTENSIONS.has(extension)) {
    const machine = head.readUInt16LE(0)
    if (COFF_HEAD_MACHINES.has(machine)) {
      const bits = machine === 0x014c || machine === 0x01c0 || machine === 0x01c4 ? 32 : 64
      return probeResult('COFF', 'coff', {
        bits, endian: 'LE', machine, machine_name: SCAN_MACHINES.get(machine) ?? `0x${machine.toString(16)}`, kind: 'object',
        status: 'truncated',
      })
    }
  }
  return null
}

function scanLabel(file) {
  if (file.format === 'unknown') return 'unknown'
  let label = `${file.format}${file.bits ? file.bits : ''}`
  if (file.format === 'Mach-O fat' && file.architectures) label += `×${file.architectures}`
  if (file.status && file.status !== 'ok') label += ` [${file.status}]`
  return label
}

function scanText(result) {
  const lines = [
    `bin_scan · ${result.count} file(s) · ${result.recognized} recognized · ${result.unknown} unknown · ${result.elapsed_ms} ms`,
    `root: ${result.root} · bytes: ${result.total_bytes}${result.include_unknown ? '' : ' · unknown excluded'}`,
  ]
  for (const [label, stats] of Object.entries(result.by_format).sort((a, b) => b[1].count - a[1].count || a[0].localeCompare(b[0]))) {
    lines.push(`  ${label}: ${stats.count} file(s), ${stats.bytes} bytes`)
  }
  lines.push('')
  for (const file of result.files) lines.push(`  ${file.path}  ${file.size}  ${file.label}`)
  if (result.truncated) lines.push('truncated: stopped at the file or time limit')
  return lines.join('\n')
}

function csvCell(value) {
  const text = String(value ?? '')
  return /[",\r\n]/u.test(text) ? `"${text.replace(/"/gu, '""')}"` : text
}

function scanCsv(result) {
  const fields = ['path', 'label', 'format', 'bits', 'status', 'size', 'machine', 'machine_name', 'kind', 'endian', 'architectures']
  const rows = result.files.map((file) => fields.map((field) => csvCell(file[field])).join(','))
  return [fields.join(','), ...rows].join('\n')
}

function createRuntime(config = {}, resolveWorkspace = async () => process.cwd()) {
  const fixedRoot = typeof config.projectRoot === 'string' && config.projectRoot.trim().length > 0 ? path.resolve(config.projectRoot) : ''
  const maxFileBytes = clampInt(config.maxFileBytes, 134217728, 1048576, 1073741824)
  const maxScanFiles = clampInt(config.maxScanFiles, 2000, 50, 20000)
  const defaultLimit = clampInt(config.defaultLimit, 500, 10, 5000)
  const cacheEntries = clampInt(config.cacheEntries, 4, 0, 32)
  const cacheMaxBytes = clampInt(config.cacheMaxBytes, 16 * 1024 * 1024, 0, 128 * 1024 * 1024)
  const objdump = typeof config.objdump === 'string' && config.objdump.trim().length > 0 ? config.objdump : 'objdump'
  const verifier = typeof config.signatureVerifier === 'string' && config.signatureVerifier.trim().length > 0 ? config.signatureVerifier : 'powershell.exe'
  const cache = new Map()
  let cacheHits = 0
  let cacheEvictions = 0

  async function rootOf(exec, sessionId) {
    if (fixedRoot.length > 0) return fixedRoot
    const value = await resolveWorkspace(exec, sessionId)
    return path.resolve(typeof value === 'string' && value.length > 0 ? value : process.cwd())
  }

  async function resolvePath(input, root) {
    if (typeof input !== 'string' || input.trim().length === 0) throw new Error('path is required')
    const candidate = path.isAbsolute(input) ? path.resolve(input) : path.resolve(root, input)
    if (!isInside(root, candidate)) throw new Error('path must stay inside the configured project root')
    const real = await fs.realpath(candidate).catch(() => { throw new Error(`file not found under the project root: ${input}`) })
    const realRoot = await fs.realpath(root).catch(() => root)
    if (!isInside(realRoot, real)) throw new Error('path resolves outside the configured project root')
    const info = await fs.stat(real).catch(() => undefined)
    if (!info || !info.isFile()) throw new Error(`not a regular file: ${input}`)
    if (info.size > maxFileBytes) throw new Error(`file is too large (${info.size} bytes > ${maxFileBytes})`)
    return { file: real, display: path.relative(root, real).split(path.sep).join('/'), size: info.size }
  }

  function cacheStats() {
    return { entries: cache.size, hits: cacheHits, evictions: cacheEvictions, limit: cacheEntries, maxBytes: cacheMaxBytes, files: [...cache.keys()].map((key) => key.split('\0')[0]) }
  }

  async function load(file) {
    const info = await fs.stat(file)
    const key = `${file}\0${info.size}\0${info.mtimeMs}`
    const hit = cache.get(key)
    if (hit) {
      cacheHits += 1
      cache.delete(key)
      cache.set(key, hit)
      return hit
    }
    const buffer = await fs.readFile(file)
    let parsed
    try {
      parsed = parseBuffer(buffer)
    } catch (error) {
      throw new Error(`unsupported or malformed executable (${messageOf(error)}); expected PE (MZ), ELF, Mach-O, COFF object or archive`)
    }
    const entry = {
      buffer,
      parsed,
      size: info.size,
      sha256: crypto.createHash('sha256').update(buffer).digest('hex'),
      md5: crypto.createHash('md5').update(buffer).digest('hex'),
    }
    for (const existing of [...cache.keys()]) {
      if (existing.split('\0')[0] === file) { cache.delete(existing); cacheEvictions += 1 }
    }
    if (cacheEntries > 0 && buffer.length <= cacheMaxBytes) {
      cache.set(key, entry)
      while (cache.size > cacheEntries) { cache.delete(cache.keys().next().value); cacheEvictions += 1 }
    }
    return entry
  }

  async function inspect(input, root) {
    const { file, display } = await resolvePath(input, root)
    const entry = await load(file)
    const parsed = entry.parsed
    const limit = defaultLimit
    return {
      ok: true,
      path: display,
      source_size: entry.size,
      sha256: entry.sha256,
      md5: entry.md5,
      ...parsed,
      sections: parsed.sections.slice(0, limit),
      imports: parsed.imports.slice(0, limit),
      exports: parsed.exports.slice(0, limit),
      symbols: parsed.symbols.slice(0, limit),
      ...(parsed.members ? { members: parsed.members.slice(0, limit) } : {}),
      truncated: parsed.sections.length > limit || parsed.imports.length > limit || parsed.exports.length > limit || parsed.symbols.length > limit || (parsed.members?.length ?? 0) > limit,
    }
  }

  function infoText(result) {
    const lines = [
      `bin_info · ${result.format}${result.bits ? result.bits : ''} ${result.machine_name} ${result.kind} · ${result.source_size} bytes`,
      `path: ${result.path}`,
      `endian: ${result.endian ?? '—'} · osabi: ${result.osabi ?? '—'}`,
      `sha256: ${result.sha256}`,
      `md5: ${result.md5}`,
      `entry: ${hx(result.entry)}${result.entry_rva !== undefined ? ` (rva ${hx(result.entry_rva)})` : ''} · image_base: ${hx(result.image_base)}`,
      `counts: sections=${result.counts?.sections ?? 0} imports=${result.counts?.imports ?? 0} exports=${result.counts?.exports ?? 0} deps=${result.deps?.length ?? 0} symbols=${result.counts?.symbols ?? 0}`,
    ]
    if (result.resources?.present) lines.push(`resources: ${result.resources.typeCount} type(s) · ${result.resources.entries} entries`)
    if (result.resources?.list?.length) lines.push(`resource types: ${result.resources.list.map((item) => `${item.typeName}=${item.count}`).join(' ')}`)
    if (Array.isArray(result.members)) {
      lines.push(`archive: ${result.counts?.members ?? result.members.length} member(s) · objects=${result.counts?.objects ?? 0}`)
      if (result.members.length > 0) lines.push(`members: ${result.members.slice(0, 12).map((member) => `${member.name}(${member.format ?? '?'},${member.size}B)`).join(' ')}${result.members.length > 12 ? ` … +${result.members.length - 12}` : ''}`)
    }
    if (result.platform) {
      const platform = result.platform
      const parts = [platform.os, platform.osabi, platform.class, platform.data, platform.subsystem, platform.osVersion, platform.interpreter].filter(Boolean)
      lines.push(`platform: ${parts.join(' · ')}`)
      if (platform.linkerVersion) lines.push(`linker: ${platform.linkerVersion} · code=${platform.sizeOfCode ?? 0} · initialized=${platform.sizeOfInitializedData ?? 0} · uninitialized=${platform.sizeOfUninitializedData ?? 0}`)
    }
    if (result.checksum) lines.push(`checksum: stored=${hx(result.checksum.stored)} computed=${hx(result.checksum.computed)} ${result.checksum.ok ? 'ok' : 'MISMATCH'}`)
    if (result.sizes) lines.push(`sizes: code=${result.sizes.code} initialized=${result.sizes.initializedData} uninitialized=${result.sizes.uninitializedData} image=${result.sizes.image} headers=${result.sizes.headers} file=${result.sizes.file} overlay=${result.sizes.overlay}`)
    if (result.security) lines.push(`security: ${[...result.security.dllFlags ?? [], ...result.security.characteristics ?? []].join(', ') || 'none'}`)
    if (result.modules?.length) lines.push(`modules: ${result.modules.slice(0, 12).map((module) => `${module.module}(${module.imports}${module.ordinalImports ? `/${module.ordinalImports}ord` : ''})`).join(' ')}${result.modules.length > 12 ? ` +${result.modules.length - 12}` : ''}`)
    if (result.delayImports?.present) lines.push(`delay imports: ${result.delayImports.modules.map((module) => `${module.module}(${module.imports})`).join(' ') || 'none'}`)
    if (result.relocations) lines.push(`relocations: ${result.relocations.blocks} block(s) · ${result.relocations.entries} entry(s)`)
    if (result.dotnet?.present) lines.push(`dotnet: runtime=${result.dotnet.runtimeVersion} metadata=${result.dotnet.metadataVersion || '—'} streams=${result.dotnet.streams.length} types=${result.dotnet.typeCount ?? 0} methods=${result.dotnet.methodCount ?? 0}`)
    if (result.toolchain) lines.push(`toolchain: linker=${result.toolchain.linkerVersion || '—'} compiler=${result.toolchain.compiler || '—'}${result.toolchain.pdb ? ` · pdb=${result.toolchain.pdb}` : ''}`)
    if (result.anomalies?.length) {
      lines.push(`anomalies: ${result.anomalies.length}`)
      for (const item of result.anomalies.slice(0, 20)) lines.push(`  ${item.severity} ${item.code} · ${item.message}`)
    }
    if (result.timestamp_iso) lines.push(`timestamp: ${result.timestamp_iso}`)
    if (result.subsystem_name) lines.push(`subsystem: ${result.subsystem_name}`)
    if (result.build?.pdb) lines.push(`pdb: ${result.build.pdb}`)
    if (result.build?.build_id) lines.push(`build_id: ${result.build.build_id}`)
    if (result.build?.comment) lines.push(`comment: ${result.build.comment}`)
    if (result.deps?.length) lines.push(`deps: ${result.deps.join(', ')}`)
    if (result.soname) lines.push(`soname: ${result.soname}`)
    if (result.rpath) lines.push(`rpath: ${result.rpath}`)
    if (result.runpath) lines.push(`runpath: ${result.runpath}`)
    if (result.architectures?.length) lines.push(`architectures: ${result.architectures.map((arch) => `${arch.cpu_name}@${hx(arch.offset)}+${arch.size}`).join(', ')}`)
    if (result.resources?.version?.fixed) {
      const version = result.resources.version
      const strings = version.strings ?? {}
      lines.push(`version: ${version.fixed.fileVersion}${strings.FileDescription ? ` · ${strings.FileDescription}` : ''}${strings.CompanyName ? ` · ${strings.CompanyName}` : ''}`)
      if (version.tables?.length) lines.push(`version tables: ${version.tables.length} (${version.tables.map((table) => table.translation || 'default').join(', ')})`)
      if (strings.OriginalFilename) lines.push(`original filename: ${strings.OriginalFilename}`)
      if (version.translation) lines.push(`version language/codepage: ${version.translation}`)
    }
    if (result.resources?.icons) {
      const largest = result.resources.icons.entries.reduce((best, entry) => entry.width * entry.height > best.width * best.height ? entry : best, { width: 0, height: 0 })
      lines.push(`icons: ${result.resources.icons.count} (${largest.width}x${largest.height}, ${result.resources.icons.bytes} bytes of ICO)`)
    }
    if (result.resources?.manifest) {
      const manifest = result.resources.manifest
      lines.push(`manifest: level=${manifest.requestedExecutionLevel || '—'} uiAccess=${manifest.uiAccess || '—'} dpi=${manifest.dpiAwareness || manifest.dpiAware || '—'} supportedOS=${manifest.supportedOS.length}`)
    }
    lines.push(`signature: ${result.signature?.present ? `${result.signature.size} bytes at ${hx(result.signature.offset)}` : 'none'}`)
    if (result.security?.authenticode?.present) {
      const signers = result.security.authenticode.certificates.map((certificate) => certificate.subject?.CN || certificate.subject?.O).filter(Boolean)
      lines.push(`authenticode: ${result.security.authenticode.certificates.length} certificate(s), ${result.security.authenticode.signerCount} signer(s)${signers.length ? ` · ${signers.slice(0, 3).join(', ')}` : ''}`)
    }
    if (result.overlay?.size > 0) lines.push(`overlay: ${result.overlay.size} bytes at ${hx(result.overlay.offset)}`)
    if (result.truncated) lines.push('note: some lists were capped; use the focused tools for the full list')
    return lines.join('\n')
  }

  function sectionsText(result) {
    const lines = [`bin_sections · ${result.sections.length} section(s) · ${result.path}`]
    for (const section of result.sections) {
      const flags = Number(section.flags ?? 0)
      const executable = (flags & 0x20000000) !== 0 || (flags & 0x4) !== 0
      const writable = (flags & 0x80000000) !== 0 || (flags & 0x1) !== 0
      const kind = executable ? 'code' : writable ? 'data' : 'rodata'
      lines.push(`  ${String(section.index).padStart(3)} ${String(section.name).padEnd(20).slice(0, 20)} ${kind.padEnd(6)} ${executable && writable ? 'WX ' : ''}${hx(section.addr ?? section.virtual_address ?? 0).padStart(12)} ${String(section.size ?? section.virtual_size ?? 0).padStart(10)} off=${hx(section.offset ?? section.raw_pointer ?? 0).padStart(10)} ent=${section.entropy ?? 0} ${section.flags_text ?? ''}`)
    }
    return lines.join('\n')
  }

  function symbolsText(result, query = '') {
    const lines = [`bin_symbols · ${result.count} symbol(s) · ${result.path}`]
    if (result.symbolCounts && Object.keys(result.symbolCounts).length > 0) {
      lines.push(`  counts: ${Object.entries(result.symbolCounts).sort((a, c) => c[1] - a[1]).slice(0, 8).map(([key, value]) => `${key}=${value}`).join(' ')}`)
    }
    for (const symbol of result.symbols) {
      lines.push(`  ${hx(symbol.value ?? 0).padStart(14)} ${String(symbol.size ?? 0).padStart(8)} ${String(symbol.bind ?? '').padEnd(8)} ${String(symbol.type ?? '').padEnd(8)} ${symbol.name}${symbol.module ? ` (${symbol.module})` : ''}`)
    }
    if (query.length > 0) lines.push(`filter: ${query}`)
    return lines.join('\n')
  }

  async function symbolsOf(input = {}, root) {
    const { file, display } = await resolvePath(input.path, root)
    const { parsed } = await load(file)
    let symbols = parsed.symbols
    if (symbols.length === 0 && parsed.format === 'PE') {
      symbols = [
        ...parsed.exports.map((item) => ({ name: item.name || `#${item.ordinal}`, bind: 'export', type: item.forward ? 'forward' : 'function', value: item.rva, size: 0, module: '' })),
        ...parsed.imports.map((item) => ({ name: item.name || `#${item.ordinal}`, bind: 'import', type: 'function', value: item.iat, size: 0, module: item.module })),
      ]
    }
    if (typeof input.query === 'string' && input.query.length > 0) {
      const needle = input.query.toLowerCase()
      symbols = symbols.filter((symbol) => symbol.name.toLowerCase().includes(needle) || (symbol.module ?? '').toLowerCase().includes(needle))
    }
    const limit = clampInt(input.limit, defaultLimit, 1, 5000)
    const truncated = symbols.length > limit
    return { ok: true, path: display, count: Math.min(symbols.length, limit), total: symbols.length, symbols: symbols.slice(0, limit), symbolCounts: parsed.symbolCounts ?? null, truncated }
  }

  async function depsOf(input = {}, root) {
    const result = await inspect(input.path, root)
    return {
      ok: true,
      path: result.path,
      deps: result.deps,
      modules: result.modules ?? [],
      delayImports: result.delayImports ?? null,
      dynamic: result.dynamic ?? null,
      soname: result.soname ?? '',
      rpath: result.rpath ?? '',
      runpath: result.runpath ?? '',
    }
  }

  async function stringsOf(input = {}, root) {
    const { file, display } = await resolvePath(input.path, root)
    const { buffer } = await load(file)
    const items = extractStrings(buffer, { minLength: clampInt(input.min_length, 4, 3, 64), limit: clampInt(input.limit, 200, 1, 5000) })
    return { ok: true, path: display, count: items.length, strings: items }
  }

  async function hexdumpOf(input = {}, root) {
    const { file, display } = await resolvePath(input.path, root)
    const { buffer, size } = await load(file)
    const offset = clampInt(input.offset, 0, 0, Math.max(0, size - 1))
    const length = clampInt(input.length, 256, 1, 65536)
    const dump = hexdump(buffer, offset, length)
    return { ok: true, path: display, ...dump }
  }

  async function resourcesOf(input = {}, root) {
    const { file, display } = await resolvePath(input.path, root)
    const { buffer, parsed } = await load(file)
    const all = parsed.resources?.items ?? []
    let items = all
    if (input.type !== undefined && input.type !== null && String(input.type).length > 0) {
      const wanted = String(input.type).toLowerCase()
      items = items.filter((item) => String(item.type) === wanted || String(item.typeName).toLowerCase() === wanted)
    }
    if (typeof input.name === 'string' && input.name.length > 0) {
      const wanted = input.name.toLowerCase()
      items = items.filter((item) => String(item.name).toLowerCase() === wanted || String(item.name).toLowerCase().includes(wanted))
    }
    const total = items.length
    const limit = clampInt(input.limit, 100, 1, 500)
    const includeBase64 = input.include_base64 === true
    const maxBytes = clampInt(input.max_bytes, 65536, 1024, 262144)
    const decoded = items.slice(0, limit).map((item) => decodePeResource(buffer, item, { includeBase64, maxBytes, resources: all }))
    return { ok: true, path: display, count: decoded.length, total, items: decoded }
  }

  async function renderOf(input = {}, root) {
    const { file, display } = await resolvePath(input.path, root)
    const { buffer, parsed } = await load(file)
    const mode = typeof input.mode === 'string' && input.mode.length > 0 ? input.mode.toLowerCase() : 'sections'
    let png
    let width = 0
    let height = 0
    if (mode === 'entropy') {
      png = renderEntropy(buffer, parsed)
    } else if (mode === 'icon' || mode === 'bitmap') {
      const type = mode === 'icon' ? 3 : 2
      const candidates = (parsed.resources?.items ?? []).filter((entry) => entry.type === type)
      if (candidates.length === 0) throw new Error(`no ${mode} resource in ${display}`)
      for (const item of candidates) {
        const payload = buffer.subarray(item.offset, Math.min(buffer.length, item.offset + item.size))
        png = renderImageResource(payload, mode)
        if (png) break
      }
      if (!png) throw new Error(`could not decode any ${mode} resource in ${display}`)
    } else {
      png = renderSections(parsed)
    }
    width = png.readUInt32BE(16)
    height = png.readUInt32BE(20)
    const directory = path.resolve(root, typeof config.renderDir === 'string' && config.renderDir.trim().length > 0 ? config.renderDir : '.temp/dsh-bin/render')
    if (!isInside(root, directory)) throw new Error('renderDir must stay inside the configured project root')
    await fs.mkdir(directory, { recursive: true })
    const name = `${path.basename(display).replace(/[^A-Za-z0-9._-]/gu, '_')}-${mode}.png`
    const output = path.join(directory, name)
    await fs.writeFile(output, png)
    return {
      ok: true,
      path: display,
      mode,
      file: path.relative(root, output).split(path.sep).join('/'),
      width,
      height,
      bytes: png.length,
      base64: input.include_base64 === true ? png.toString('base64') : '',
    }
  }

  async function scanOf(input = {}, root) {
    const base = await resolveRoot(input.root, root)
    const started = Date.now()
    const deadline = started + clampInt(input.timeout_ms, 60000, 1000, 300000)
    const includeUnknown = input.include_unknown !== false
    const files = []
    const stack = [base]
    let truncated = false
    let scanned = 0
    let recognized = 0
    let unknown = 0
    while (stack.length > 0 && scanned < maxScanFiles && Date.now() < deadline) {
      const directory = stack.pop()
      let entries
      try { entries = await fs.readdir(directory, { withFileTypes: true }) } catch { continue }
      for (const entry of entries) {
        if (scanned >= maxScanFiles || Date.now() >= deadline) { truncated = true; break }
        if (entry.isDirectory()) {
          if (entry.name.startsWith('.') || IGNORE_DIRS.has(entry.name)) continue
          stack.push(path.join(directory, entry.name))
          continue
        }
        if (!entry.isFile()) continue
        const extension = path.extname(entry.name).toLowerCase()
        const file = path.join(directory, entry.name)
        let info
        try { info = await fs.stat(file) } catch { continue }
        if (info.size > maxFileBytes) continue
        let format = null
        try {
          const handle = await fs.open(file, 'r')
          try {
            const head = Buffer.alloc(64)
            const { bytesRead } = await handle.read(head, 0, 64, 0)
            format = await probeBinary(handle, head.subarray(0, bytesRead), extension, info.size)
          } finally {
            await handle.close()
          }
        } catch { continue }
        if (!format && !EXEC_EXTENSIONS.has(extension)) continue
        scanned += 1
        if (format) {
          recognized += 1
        } else {
          unknown += 1
          if (!includeUnknown) continue
          format = { format: 'unknown', family: 'unknown', bits: 0, endian: '', machine: 0, machine_name: '', kind: '', status: 'unknown' }
        }
        const item = {
          path: path.relative(base, file).split(path.sep).join('/'),
          size: info.size,
          ...format,
        }
        item.label = scanLabel(item)
        files.push(item)
      }
    }
    if (scanned >= maxScanFiles || Date.now() >= deadline) truncated = true
    const byFormat = {}
    let totalBytes = 0
    for (const file of files) {
      totalBytes += file.size
      const bucket = byFormat[file.label] ?? { count: 0, bytes: 0 }
      bucket.count += 1
      bucket.bytes += file.size
      byFormat[file.label] = bucket
    }
    return {
      ok: true,
      root: path.relative(root, base).split(path.sep).join('/') || '.',
      count: files.length,
      scanned,
      recognized,
      unknown,
      total_bytes: totalBytes,
      include_unknown: includeUnknown,
      by_format: byFormat,
      files,
      truncated,
      elapsed_ms: Date.now() - started,
    }
  }

  async function resolveRoot(input, root) {
    let candidate = root
    if (typeof input === 'string' && input.trim().length > 0) {
      candidate = path.isAbsolute(input) ? path.resolve(input) : path.resolve(root, input)
      if (!isInside(root, candidate)) throw new Error('root must stay inside the configured project root')
    }
    const real = await fs.realpath(candidate).catch(() => { throw new Error(`root not found: ${input ?? '.'}`) })
    const info = await fs.stat(real)
    if (!info.isDirectory()) throw new Error(`root is not a directory: ${input ?? '.'}`)
    return real
  }

  async function disasmOf(input = {}, root) {
    const { file, display } = await resolvePath(input.path, root)
    const limit = clampInt(input.limit, 200, 20, 2000)
    const result = await runProcess(objdump, ['-d', '--no-show-raw-insn', file], { timeoutMs: clampInt(input.timeout_ms, 30000, 1000, 300000), stopAfterLines: limit + 64 })
    if (result.exit_code !== 0 && !result.stopped) throw new Error(`objdump failed (${result.exit_code}): ${result.output.trim().slice(0, 300) || 'no output'}`)
    const allLines = result.stdout.split(/\r?\n/u).filter((line) => line.trim().length > 0)
    const lines = allLines.slice(0, limit)
    return { ok: true, path: display, lines, count: lines.length, truncated: allLines.length > limit || result.stopped, elapsed_ms: result.elapsed_ms ?? 0 }
  }

  async function verifyOf(input = {}, root) {
    if (process.platform !== 'win32') throw new Error('Authenticode verification is only available on Windows')
    const { file, display } = await resolvePath(input.path, root)
    const script = "$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $s=Get-AuthenticodeSignature -LiteralPath $env:DSH_VERIFY_PATH; $c=$s.SignerCertificate; $na=''; $tp=''; if($c){$na=[string]$c.NotAfter; $tp=[string]$c.Thumbprint}; $ts=$s.TimeStamperCertificate; $ta=''; $tsa=''; if($ts){$ta=[string]$ts.NotAfter; $tsa=[string]$ts.Subject}; [pscustomobject]@{Status=[string]$s.Status; StatusMessage=[string]$s.StatusMessage; Subject=[string]$s.SignerCertificate.Subject; Issuer=[string]$s.SignerCertificate.Issuer; NotAfter=$na; Thumbprint=$tp; TimestampSubject=$tsa; TimestampNotAfter=$ta} | ConvertTo-Json -Compress"
    const encoded = Buffer.from(script, 'utf16le').toString('base64')
    const result = await runProcess(verifier, ['-NoProfile', '-NonInteractive', '-EncodedCommand', encoded], { timeoutMs: clampInt(input.timeout_ms, 30000, 1000, 300000), env: { DSH_VERIFY_PATH: file } })
    const text = result.stdout.trim()
    if (text.length === 0) throw new Error(`signature verifier produced no output (exit ${result.exit_code})${result.stderr.trim() ? `: ${result.stderr.trim().slice(0, 200)}` : ''}`)
    let parsed
    try { parsed = JSON.parse(text) } catch { throw new Error(`signature verifier returned unreadable output: ${text.slice(0, 200)}`) }
    return { ok: true, path: display, status: parsed.Status ?? '', message: parsed.StatusMessage ?? '', subject: parsed.Subject ?? '', issuer: parsed.Issuer ?? '', notAfter: parsed.NotAfter ?? '', thumbprint: parsed.Thumbprint ?? '', timestampSubject: parsed.TimestampSubject ?? '', timestampNotAfter: parsed.TimestampNotAfter ?? '' }
  }

  const toolDefinitions = [
    defineTool({
      name: 'bin_scan',
      description: 'Find executable/object binaries in a project tree. Use before bin_info when the path is unknown. Probes headers for PE32/PE64, ELF32/ELF64, Mach-O32/64/fat, COFF32/64 and ar archives (.lib/.a), returning relative path, size, format, bits, endian, machine, kind, status and label. Supports text/json/csv output and optional unknown-file filtering. Skips hidden, dependency and build directories. Bounded by file count and a deadline.',
      parameters: {
        root: { type: 'string', description: 'Optional directory relative to the configured project root; defaults to the project root.' },
        timeout_ms: { type: 'number', description: 'Optional scan deadline in milliseconds (1000..300000, default 60000).' },
        output: { type: 'string', description: 'Output format: "text" (default), "json" (structured object) or "csv" (one row per file).' },
        include_unknown: { type: 'boolean', description: 'Include extension-matched files whose magic is unknown (default true). Set false to return only recognized binaries/archives.' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) {
        const result = await scanOf(args, await rootOf(exec))
        const output = typeof args.output === 'string' ? args.output.toLowerCase() : 'text'
        if (output === 'json') return JSON.stringify(result, null, 2)
        if (output === 'csv') return scanCsv(result)
        if (output !== 'text') throw new Error('output must be text, json, or csv')
        return scanText(result)
      },
    }),
    defineTool({
      name: 'bin_info',
      description: 'Profile one PE/ELF/Mach-O/COFF/archive binary end to end. Returns format, bits, endian, machine, entry (VA + RVA), image base, section/import/export/dependency counts, PE version strings and icon count, manifest execution level/DPI/supportedOS, PDB/build-id, certificate-table summary, .NET type/method counts, COFF symbols and overlay size. Use as the first call for a known path; read-only.',
      parameters: { path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/bshost.exe"), or an absolute path inside it. Read-only.' } },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) { return infoText(await inspect(args.path, await rootOf(exec))) },
    }),
    defineTool({
      name: 'bin_sections',
      description: 'List PE/ELF/Mach-O/COFF sections with name, address, size, file offset, entropy and flag text. Section offset is a file offset and can be passed to bin_hexdump; use bin_info first for counts.',
      parameters: { path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/bshost.exe"), or an absolute path inside it. Read-only.' } },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) { return sectionsText(await inspect(args.path, await rootOf(exec))) },
    }),
    defineTool({
      name: 'bin_symbols',
      description: 'List symbols, imports and exports. ELF and Mach-O use .symtab/.dynsym or nlist; COFF objects use the COFF symbol table; PE has no static symbols, so exports then imports are listed. The full symbol list is filtered before limit is applied. query is a case-insensitive substring of name or module; limit caps rows. Values are VAs (ELF/Mach-O symbols, PE IAT) or RVAs (PE exports).',
      parameters: {
        path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/bshost.exe"), or an absolute path inside it. Read-only.' },
        query: { type: 'string', description: 'Optional case-insensitive substring matched against symbol name or module; omit to list all.' },
        limit: { type: 'number', description: 'Maximum rows to return (1..5000, default 500); extra rows are truncated.' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) { return symbolsText(await symbolsOf(args, await rootOf(exec)), args.query ?? '') },
    }),
    defineTool({
      name: 'bin_deps',
      description: 'List dynamic dependencies: PE import modules, ELF DT_NEEDED plus SONAME/RPATH/RUNPATH, or Mach-O dylibs. Read-only; use bin_info when you need counts.',
      parameters: { path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/bshost.exe"), or an absolute path inside it. Read-only.' } },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) {
        const result = await depsOf(args, await rootOf(exec))
        const lines = [`bin_deps · ${result.deps.length} dependency(ies) · ${result.path}`, ...result.deps.map((dep) => `  ${dep}`)]
        if (result.modules.length > 0) lines.push(`modules: ${result.modules.map((module) => `${module.module}(${module.imports})`).join(' ')}`)
        if (result.delayImports?.present) lines.push(`delay imports: ${result.delayImports.modules.map((module) => `${module.module}(${module.imports})`).join(' ') || 'none'}`)
        if (result.dynamic) {
          const tags = Object.entries(result.dynamic.tags).filter(([key]) => ['init', 'fini', 'init-array', 'fini-array', 'flags', 'flags-1', 'bind-now', 'textrel'].includes(key))
          lines.push(`dynamic: bindNow=${result.dynamic.bindNow}${tags.length ? ` · ${tags.map(([key, value]) => `${key}=${value}`).join(' ')}` : ''}`)
        }
        if (result.soname) lines.push(`soname: ${result.soname}`)
        if (result.rpath) lines.push(`rpath: ${result.rpath}`)
        if (result.runpath) lines.push(`runpath: ${result.runpath}`)
        return lines.join('\n')
      },
    }),
    defineTool({
      name: 'bin_strings',
      description: 'Extract printable ASCII and UTF-16LE runs with file offsets. Use bin_hexdump at an offset to inspect the bytes. min_length is in characters; limit caps results.',
      parameters: {
        path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/bshost.exe"), or an absolute path inside it. Read-only.' },
        min_length: { type: 'number', description: 'Minimum printable run in characters (3..64, default 4); shorter runs are skipped.' },
        limit: { type: 'number', description: 'Maximum strings to return (1..5000, default 200); extra results are truncated.' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) {
        const result = await stringsOf(args, await rootOf(exec))
        return [`bin_strings · ${result.count} string(s) · ${result.path}`, ...result.strings.map((item) => `  ${hx(item.offset)}  ${item.text}`)].join('\n')
      },
    }),
    defineTool({
      name: 'bin_hexdump',
      description: 'Dump raw bytes at a file offset with offset/hex/ASCII columns (16 bytes per row). offset is 0-based bytes; length is bytes and is capped at 65536. Use bin_sections or bin_strings offsets directly.',
      parameters: {
        path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/bshost.exe"), or an absolute path inside it. Read-only.' },
        offset: { type: 'number', description: '0-based starting byte offset (default 0).' },
        length: { type: 'number', description: 'Number of bytes to dump (1..65536, default 256); capped at 64 KiB.' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) {
        const result = await hexdumpOf(args, await rootOf(exec))
        return [`bin_hexdump · ${result.path} @ ${hx(result.offset)} · ${result.length} byte(s) of ${result.total}`, ...result.lines.map((line) => `  ${line.offset.toString(16).padStart(8, '0')}  ${line.hex}  ${line.ascii}`)].join('\n')
      },
    }),
    defineTool({
      name: 'bin_resources',
      description: 'List and decode PE resources: dialogs, menus, accelerators, string tables, icons, cursors, bitmaps, fonts and RC data. Structured resources come back as JSON (dialog controls, menu items, string tables, icon/cursor metadata); binary payloads return base64 only when include_base64 is true. Use after bin_info when its resources summary shows GUI types.',
      parameters: {
        path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/app.exe"), or an absolute path inside it. Read-only.' },
        type: { type: 'string', description: 'Optional resource type filter, either the numeric id (5, 4, 6, 9, ...) or the name (dialog, menu, string, accelerator, icon, bitmap, cursor).' },
        name: { type: 'string', description: 'Optional resource name filter (case-insensitive substring).' },
        limit: { type: 'number', description: 'Maximum resources to return (1..500, default 100).' },
        include_base64: { type: 'boolean', description: 'Include base64 for binary resources. Off by default to keep model output small.' },
        max_bytes: { type: 'number', description: 'Maximum bytes encoded per binary resource (1024..262144, default 65536); larger payloads are marked truncated.' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) {
        const result = await resourcesOf(args, await rootOf(exec))
        const lines = [`bin_resources · ${result.count}/${result.total} resource(s) · ${result.path}`]
        for (const item of result.items) {
          lines.push(`  ${item.typeName}/${item.name} lang=${item.language} size=${item.size} ${item.format}`)
          if (item.format === 'json') lines.push(`    ${JSON.stringify(item.value).slice(0, 1200)}`)
          else if (item.format === 'text') lines.push(`    ${String(item.text).slice(0, 400).replace(/\s+/gu, ' ')}`)
          else if (item.format === 'base64') lines.push(`    [base64 ${item.bytes} bytes${item.truncated ? ' truncated' : ''}${item.base64 ? `] ${item.base64.slice(0, 4000)}` : '] (set include_base64=true)'}`)
          else if (item.format === 'error') lines.push(`    error: ${item.error}`)
        }
        return lines.join('\n')
      },
    }),
    defineTool({
      name: 'bin_render',
      description: 'Render a PNG visualisation of a binary: sections layout, entropy heatmap, or the first icon/bitmap resource. Saves the PNG under the project root (default .temp/dsh-bin/render) and returns its relative path and dimensions, so a multimodal model can read the image with read_image. Set include_base64 to return the PNG bytes inline.',
      parameters: {
        path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/app.exe"), or an absolute path inside it. Read-only.' },
        mode: { type: 'string', description: 'Visualisation mode: sections (default), entropy, icon, or bitmap.' },
        include_base64: { type: 'boolean', description: 'Return the PNG bytes as base64 in the text output. Off by default; prefer reading the saved file with read_image.' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) {
        const result = await renderOf(args, await rootOf(exec))
        const lines = [
          `bin_render · ${result.mode} · ${result.width}x${result.height} · ${result.bytes} bytes`,
          `png: ${result.file}`,
          `source: ${result.path}`,
        ]
        if (result.base64.length > 0) lines.push('', `base64: ${result.base64}`)
        return lines.join('\n')
      },
    }),
    defineTool({
      name: 'bin_disasm',
      description: 'Disassemble a binary with the external objdump if it is on PATH or configured. Streams the output and stops once limit lines are collected, returning AT&T disassembly plus truncated/elapsed_ms. Use it only as a lightweight entry-point view; returns an actionable error when objdump is unavailable.',
      parameters: {
        path: { type: 'string', required: true, description: 'Binary path relative to the configured project root (for example "bin/app.exe"), or an absolute path inside it. Read-only.' },
        limit: { type: 'number', description: 'Maximum disassembly lines to return (20..2000, default 200).' },
        timeout_ms: { type: 'number', description: 'Optional objdump deadline in milliseconds (1000..300000, default 30000).' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) {
        const result = await disasmOf(args, await rootOf(exec))
        return [`bin_disasm · ${result.path} · ${result.count} lines${result.truncated ? ' (truncated)' : ''} · ${result.elapsed_ms} ms`, ...result.lines].join('\n')
      },
    }),
    defineTool({
      name: 'bin_verify',
      description: 'Verify the Authenticode signature of a Windows PE with the OS verifier (Get-AuthenticodeSignature). Returns status, message, signer subject/issuer, expiry, thumbprint and optional timestamp certificate details. Windows-only; use bin_info for certificate parsing on other platforms.',
      parameters: {
        path: { type: 'string', required: true, description: 'Binary path relative to the configured project root, or an absolute path inside it. Read-only.' },
        timeout_ms: { type: 'number', description: 'Optional verifier deadline in milliseconds (1000..300000, default 30000).' },
      },
      output: { schema: { type: 'string' }, render: (_args, value) => [{ type: 'text', text: value }] },
      async execute(args, exec) {
        const result = await verifyOf(args, await rootOf(exec))
        return [
          `bin_verify · ${result.path}`,
          `status: ${result.status}`,
          `message: ${result.message}`,
          `subject: ${result.subject}`,
          `issuer: ${result.issuer}`,
          `notAfter: ${result.notAfter}`,
          `thumbprint: ${result.thumbprint}`,
          `timestampSubject: ${result.timestampSubject}`,
          `timestampNotAfter: ${result.timestampNotAfter}`,
        ].join('\n')
      },
    }),
  ]

  return {
    rootOf, inspect, scanOf, symbolsOf, depsOf, stringsOf, hexdumpOf, resourcesOf, renderOf, disasmOf, verifyOf,
    infoText, sectionsText, symbolsText, toolDefinitions, cacheStats, maxBodyBytes: 64 * 1024, maxFileBytes,
  }
}

export const __test = { createRuntime }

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
    if (agent && ctx.workingDirectory?.ensure) {
      try { return await ctx.workingDirectory.ensure(agent, exec?.signal) } catch { /* fall through to cwd */ }
    }
    return process.cwd()
  }
  const rt = createRuntime(config, resolveWorkspace)
  const { scanOf, symbolsOf, depsOf, stringsOf, hexdumpOf, resourcesOf, renderOf, disasmOf, verifyOf, infoText, sectionsText, symbolsText } = rt
  for (const tool of rt.toolDefinitions) {
    ctx.effect(() => ctx.tools.register(tool), `bshubit-bin-inspect: ${tool.name}`)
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
          if (!ACTIONS.has(action)) throw new Error(`action must be ${ACTION_HINT}`)
          const root = await rt.rootOf(null, typeof body.sessionId === 'string' ? body.sessionId : undefined)
          let result
          if (action === 'scan') result = await rt.scanOf({ root: body.root, timeout_ms: body.timeout_ms, include_unknown: body.include_unknown }, root)
          else if (action === 'info') result = await rt.inspect(body.path, root)
          else if (action === 'sections') {
            const info = await rt.inspect(body.path, root)
            result = { ok: true, path: info.path, sections: info.sections }
          } else if (action === 'symbols') {
            result = await rt.symbolsOf({ path: body.path, query: body.query, limit: body.limit }, root)
          } else if (action === 'deps') {
            const info = await rt.inspect(body.path, root)
            result = { ok: true, path: info.path, deps: info.deps, soname: info.soname ?? '', rpath: info.rpath ?? '', runpath: info.runpath ?? '' }
          } else if (action === 'strings') result = await rt.stringsOf({ path: body.path, min_length: body.min_length, limit: body.limit }, root)
          else if (action === 'resources') result = await rt.resourcesOf({ path: body.path, type: body.type, name: body.name, limit: body.limit, include_base64: body.include_base64, max_bytes: body.max_bytes }, root)
          else if (action === 'render') result = await rt.renderOf({ path: body.path, mode: body.mode, include_base64: true }, root)
          else if (action === 'disasm') result = await rt.disasmOf({ path: body.path, limit: body.limit, timeout_ms: body.timeout_ms }, root)
          else if (action === 'verify') result = await rt.verifyOf({ path: body.path, timeout_ms: body.timeout_ms }, root)
          else result = await rt.hexdumpOf({ path: body.path, offset: body.offset, length: body.length }, root)
          sendJson(res, 200, result)
        } catch (error) {
          sendJson(res, 400, { ok: false, error: messageOf(error) })
        }
      },
    }), `bshubit-bin-inspect: POST ${ROUTE}`)
  })

  ctx.inject(['commands'], (commandCtx) => {
    commandCtx.effect(() => commandCtx.commands.register({
      name: 'bin',
      description: 'Inspect a PE/ELF/Mach-O binary or scan a project for binaries: info, sections, symbols, deps, strings, hexdump, resources, render, disasm, verify, scan',
      input: { hint: 'info|sections|symbols|deps|strings|hexdump|resources|render|disasm|verify <path> · scan [root]' },
      async handler(invocation) {
        const usage = 'Usage: /bin info|sections|symbols|deps|strings|hexdump|resources|render|disasm|verify <path> · /bin scan [root]'
        const match = /^\s*([a-z]+)\s*([\s\S]*)$/.exec(invocation.rawInput ?? '')
        if (!match) return { kind: 'error', text: usage }
        const action = match[1]
        const rest = match[2].trim()
        try {
          const root = await rt.rootOf({ agent: invocation.agent, signal: invocation.signal })
          if (action === 'scan') {
            const result = await rt.scanOf({ root: rest || undefined }, root)
            return { kind: result.count > 0 ? 'success' : 'error', text: scanText(result) }
          }
          if (!ACTIONS.has(action) || action === 'scan') return { kind: 'error', text: usage }
          const [target, ...extra] = rest.split(/\s+/u)
          if (!target) return { kind: 'error', text: usage }
          if (action === 'info') return { kind: 'success', text: infoText(await rt.inspect(target, root)) }
          if (action === 'sections') return { kind: 'success', text: sectionsText(await rt.inspect(target, root)) }
          if (action === 'symbols') return { kind: 'success', text: symbolsText(await symbolsOf({ path: target, query: extra.join(' ') }, root), extra.join(' ')) }
          if (action === 'resources') {
            const result = await resourcesOf({ path: target, type: extra[0] }, root)
            return { kind: 'success', text: [`bin_resources · ${result.count}/${result.total} · ${result.path}`, ...result.items.map((item) => `  ${item.typeName}/${item.name} ${item.format} ${item.size}B`)].join('\n') }
          }
          if (action === 'render') {
            const result = await renderOf({ path: target, mode: extra[0] || 'sections' }, root)
            return { kind: 'success', text: `bin_render · ${result.mode} · ${result.width}x${result.height} · png: ${result.file}` }
          }
          if (action === 'disasm') {
            const result = await disasmOf({ path: target, limit: Number(extra[0]) || 200 }, root)
            return { kind: 'success', text: [`bin_disasm · ${result.path}${result.truncated ? ' (truncated)' : ''} · ${result.elapsed_ms} ms`, ...result.lines].join('\n') }
          }
          if (action === 'verify') {
            const result = await verifyOf({ path: target }, root)
            return { kind: result.status === 'Valid' ? 'success' : 'error', text: `bin_verify · ${result.status} · ${result.subject}` }
          }
          if (action === 'deps') {
            const result = await depsOf({ path: target }, root)
            return { kind: 'success', text: [`bin_deps · ${result.deps.length}`, ...result.deps].join('\n') }
          }
          if (action === 'strings') {
            const result = await stringsOf({ path: target }, root)
            return { kind: 'success', text: [`bin_strings · ${result.count}`, ...result.strings.map((item) => `  ${item.offset} ${item.text}`)].join('\n') }
          }
          const result = await hexdumpOf({ path: target }, root)
          return { kind: 'success', text: [`bin_hexdump · ${result.path}`, ...result.lines.map((line) => `  ${line.offset.toString(16)} ${line.hex} ${line.ascii}`)].join('\n') }
        } catch (error) {
          return { kind: 'error', text: messageOf(error) }
        }
      },
    }), 'bshubit-bin-inspect: /bin command')
  })
}
