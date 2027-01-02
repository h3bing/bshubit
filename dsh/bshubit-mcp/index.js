/**
 * bshubit MCP bridge — Host half.
 *
 * Registers bshubit's eight local MCP servers with the DSH MCP manager. The
 * server binaries are resolved from an optional projectRoot, BSHUBIT_ROOT, or
 * the current Session's working directory, so the bundle carries no machine
 * specific absolute path.
 */
import path from 'node:path'
import { promises as fs } from 'node:fs'

export const name = 'bshubit-mcp'
export const inject = ['mcpManager', 'workingDirectory', 'agents']

const SERVERS = [
  { name: 'imagemcp', executable: 'imagemcp.exe' },
  { name: 'audiomcp', executable: 'audiomcp.exe' },
  { name: 'videomcp', executable: 'videomcp.exe' },
  { name: 'guimcp', executable: 'guimcp.exe' },
  { name: 'gismcp', executable: 'gismcp.exe' },
  { name: 'binmcp', executable: 'binmcp.exe' },
  { name: 'docmcp', executable: 'docmcp.exe' },
  { name: 'gbcadmcp', executable: 'gbcadmcp.exe' },
]

async function isDirectory(candidate) {
  const info = await fs.stat(candidate).catch(() => undefined)
  return info !== undefined && info.isDirectory()
}

async function hasServers(root) {
  if (typeof root !== 'string' || root.length === 0) return false
  const info = await fs.stat(path.join(root, 'bin', 'imagemcp.exe')).catch(() => undefined)
  return info !== undefined && info.isFile()
}

async function findRoot(ctx, config, agent) {
  const candidates = []
  const add = (value) => {
    if (typeof value === 'string' && value.trim().length > 0) candidates.push(path.resolve(value))
  }
  add(config.projectRoot)
  add(process.env.BSHUBIT_ROOT)
  if (agent && ctx.workingDirectory?.ensure) {
    try { add(await ctx.workingDirectory.ensure(agent)) } catch { /* fall through */ }
  }
  add(process.cwd())
  const expanded = []
  for (const candidate of candidates) {
    let current = candidate
    for (let depth = 0; depth < 8; depth += 1) {
      expanded.push(current)
      const parent = path.dirname(current)
      if (parent === current) break
      current = parent
    }
  }
  for (const candidate of [...new Set(expanded)]) {
    if (await hasServers(candidate)) return candidate
  }
  return ''
}

export function apply(ctx, config = {}) {
  let registered = false
  const registerAll = async (agent) => {
    if (registered) return
    const root = await findRoot(ctx, config, agent)
    if (root.length === 0) return
    registered = true
    for (const server of SERVERS) {
      const entry = {
        transport: 'stdio',
        command: path.join(root, 'bin', server.executable),
        cwd: root,
        startupTimeoutMs: Number.isFinite(config.startupTimeoutMs) ? config.startupTimeoutMs : 30000,
        toolCallTimeoutMs: Number.isFinite(config.toolCallTimeoutMs) ? config.toolCallTimeoutMs : 180000,
        toolLoading: 'on-demand',
      }
      try {
        ctx.mcpManager.register(server.name, entry)
      } catch {
        registered = false
        break
      }
    }
  }
  ctx.on('agent/created', (agent) => { void registerAll(agent) })
  for (const handle of ctx.agents?.list?.() ?? []) {
    const agent = handle?.agent ?? handle
    if (agent) void registerAll(agent)
    if (registered) break
  }
  void registerAll(undefined)
}

export const __test = { SERVERS, findRoot, hasServers, isDirectory }
