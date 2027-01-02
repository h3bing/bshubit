import path from 'node:path'
import { promises as fs } from 'node:fs'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { spawnSync } from 'node:child_process'
import { parseZip } from '../lib/zip.js'

const repoRoot = fileURLToPath(new URL('../../..', import.meta.url))
const bundleRoot = fileURLToPath(new URL('..', import.meta.url))
const fixtures = fileURLToPath(new URL('./fixtures', import.meta.url))
const workspace = path.join(repoRoot, '.temp', `artifact-packer-test-${process.pid}-${Date.now()}`)
await fs.mkdir(workspace, { recursive: true })
const mod = await import(pathToFileURL(path.join(bundleRoot, 'index.js')).href)
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }

async function write(rel, data) {
  const target = path.join(workspace, ...rel.split('/'))
  await fs.mkdir(path.dirname(target), { recursive: true })
  await fs.writeFile(target, data)
  return target
}
await write('src/site/index.html', '<h1>site</h1>\n')
await write('src/site/assets/style.css', 'body{color:#123}\n')
await write('src/site/node_modules/skip.txt', 'skip\n')
await write('src/site/.git/config', 'skip\n')
await write('src/site/sub/note.txt', 'nested\n')
await write('src/app/hello.exe', await fs.readFile(path.join(fixtures, 'hello.exe')))
await write('src/app/libtcc.dll', await fs.readFile(path.join(fixtures, 'libtcc.dll')))
await write('src/app/data.txt', 'bundle-data\n')
await write('src/app/sub/extra.txt', 'extra\n')
await write('src/app/node_modules/skip.txt', 'skip\n')
await write('src/app/.temp/skip.tmp', 'skip\n')

const tools = []
const routes = []
const commands = []
const ctx = {
  effect(fn) { return fn() },
  tools: { register(tool) { tools.push(tool); return () => {} } },
  inject(deps, cb) {
    if (deps.includes('webServer')) cb({ effect(fn) { fn() }, webServer: { register(route) { routes.push(route); return () => {} } } })
    if (deps.includes('commands')) cb({ effect(fn) { fn() }, commands: { register(command) { commands.push(command); return () => {} } } })
  },
}
mod.apply(ctx, { projectRoot: workspace, maxFileBytes: 64 * 1024 * 1024, maxTotalBytes: 128 * 1024 * 1024, timeoutMs: 120000 })
const tool = (name) => tools.find((item) => item.name === name)
const exec = { signal: new AbortController().signal }

check('tools registered', tools.map((item) => item.name).join(',') === 'artifact_pack,artifact_info')
check('route registered', routes.length === 1 && routes[0].path === '/api/bshubit/artifact-packer' && routes[0].auth === 'required')
check('command registered', commands.length === 1 && commands[0].name === 'pack')

const zipText = await tool('artifact_pack').execute({ path: 'src/site', output: 'dist/site.zip', format: 'zip' }, exec)
check('ZIP pack text', zipText.includes('artifact_pack · zip') && zipText.includes('dist/site.zip') && zipText.includes('sha256:'), zipText.split('\n')[0])
const zipPath = path.join(workspace, 'dist/site.zip')
const zipBuffer = await fs.readFile(zipPath)
const zipParsed = parseZip(zipBuffer)
check('ZIP excludes default dirs', zipParsed.entries.map((e) => e.name).join(',') === 'assets/style.css,index.html,sub/note.txt', zipParsed.entries.map((e) => e.name).join(','))
const infoText = await tool('artifact_info').execute({ path: 'dist/site.zip', limit: 2 }, exec)
check('ZIP info text', infoText.includes('artifact_info · zip') && infoText.includes('truncated: showing 2 of 3 entries') && infoText.includes('index.html'), infoText.split('\n')[0])

let existsError = ''
try { await tool('artifact_pack').execute({ path: 'src/site', output: 'dist/site.zip', format: 'zip' }, exec) } catch (error) { existsError = error.message }
check('existing output rejected', existsError.includes('output already exists'), existsError)
const overwriteText = await tool('artifact_pack').execute({ path: 'src/site', output: 'dist/site.zip', format: 'zip', overwrite: true }, exec)
check('overwrite allowed', overwriteText.includes('dist/site.zip'))

const defaultText = await tool('artifact_pack').execute({ path: 'src/site', format: 'zip' }, exec)
check('default sibling output', defaultText.includes('src/site.zip') && await fs.stat(path.join(workspace, 'src/site.zip')).then(() => true, () => false))
const excluded = await tool('artifact_pack').execute({ path: 'src/site', output: 'dist/site-custom.zip', format: 'zip', exclude: 'sub,assets' }, exec)
const excludedParsed = parseZip(await fs.readFile(path.join(workspace, 'dist/site-custom.zip')))
check('custom excludes', excludedParsed.entries.map((e) => e.name).join(',') === 'index.html', excludedParsed.entries.map((e) => e.name).join(','))

let escapeError = ''
try { await tool('artifact_pack').execute({ path: '../outside', format: 'zip' }, exec) } catch (error) { escapeError = error.message }
check('input escape rejected', escapeError.includes('project root'), escapeError)
let outputEscape = ''
try { await tool('artifact_pack').execute({ path: 'src/site', output: '../outside.zip', format: 'zip' }, exec) } catch (error) { outputEscape = error.message }
check('output escape rejected', outputEscape.includes('project root'), outputEscape)
let badFormat = ''
try { await tool('artifact_pack').execute({ path: 'src/site', output: 'dist/site.tar', format: 'zip' }, exec) } catch (error) { badFormat = error.message }
check('ZIP extension enforced', badFormat.includes('.zip'), badFormat)

const sfxAvailable = process.platform === 'win32' && await fs.stat(path.join(bundleRoot, 'tools/win32/sfxpack.exe')).then(() => true, () => false)
if (sfxAvailable) {
  let missingEntry = ''
  try { await tool('artifact_pack').execute({ path: 'src/app', output: 'dist/missing.exe', format: 'sfx' }, exec) } catch (error) { missingEntry = error.message }
  check('SFX requires entry', missingEntry.includes('entry is required'), missingEntry)
  let missingFile = ''
  try { await tool('artifact_pack').execute({ path: 'src/app', output: 'dist/missing.exe', format: 'sfx', entry: 'nope.exe' }, exec) } catch (error) { missingFile = error.message }
  check('SFX entry must exist', missingFile.includes('not a packed file'), missingFile)
  let longDesc = ''
  try { await tool('artifact_pack').execute({ path: 'src/app', output: 'dist/long.exe', format: 'sfx', entry: 'hello.exe', description: 'x'.repeat(64) }, exec) } catch (error) { longDesc = error.message }
  check('SFX description limit', longDesc.includes('description is too long'), longDesc)
  let longEntry = ''
  try { await tool('artifact_pack').execute({ path: 'src/app', output: 'dist/long.exe', format: 'sfx', entry: 'sub/extra.txt' + 'x'.repeat(20) }, exec) } catch (error) { longEntry = error.message }
  check('SFX entry limit', longEntry.includes('entry path is too long') || longEntry.includes('not a packed file'), longEntry)

  const sfxText = await tool('artifact_pack').execute({ path: 'src/app', output: 'dist/app.exe', format: 'sfx', entry: 'hello.exe', description: 'gate demo' }, exec)
  check('SFX pack text', sfxText.includes('artifact_pack · sfx') && sfxText.includes('entry: hello.exe') && sfxText.includes('description: gate demo'), sfxText.split('\n')[0])
  const sfxPath = path.join(workspace, 'dist/app.exe')
  const sfxBuffer = await fs.readFile(sfxPath)
  check('SFX output is PE + trailer', sfxBuffer.subarray(0, 2).toString('latin1') === 'MZ' && sfxBuffer.subarray(sfxBuffer.length - 128, sfxBuffer.length - 120).toString('latin1') === 'BSSFX002')
  const sfxInfo = await tool('artifact_info').execute({ path: 'dist/app.exe' }, exec)
  check('SFX info text', sfxInfo.includes('artifact_info · sfx') && sfxInfo.includes('entry: hello.exe') && sfxInfo.includes('description: gate demo') && sfxInfo.includes('hello.exe') && sfxInfo.includes('data.txt'), sfxInfo.split('\n').slice(0, 5).join(' | '))
  const infoRun = spawnSync(sfxPath, ['--bsfx-info'], { encoding: 'utf8', timeout: 30000 })
  check('SFX --bsfx-info', infoRun.status === 0 && infoRun.stdout.includes('entry=hello.exe') && infoRun.stdout.includes('desc=gate demo'), (infoRun.stdout || infoRun.stderr || '').trim())
  const tempDir = path.join(workspace, 'sfx-tmp')
  await fs.mkdir(tempDir, { recursive: true })
  const run = spawnSync(sfxPath, ['alpha', 'beta'], { encoding: 'utf8', timeout: 30000, env: { ...process.env, TEMP: tempDir, TMP: tempDir, TMPDIR: tempDir } })
  check('SFX executes entry with args', run.status === 0 && run.stdout.includes('SFXHELLO bundle-data') && run.stdout.includes('ARGC 3') && run.stdout.includes('alpha') && run.stdout.includes('beta'), `${run.status} ${(run.stdout || '').trim()} ${(run.stderr || '').trim()}`)
  const extracted = await fs.readdir(tempDir).catch(() => [])
  const extractedData = extracted.length > 0 && await fs.stat(path.join(tempDir, extracted[0], 'data.txt')).then(() => true, () => false)
  check('SFX extracts payload', extracted.length > 0 && extractedData, extracted.join(','))
  const repack = await tool('artifact_pack').execute({ path: 'src/app', output: 'dist/app2.exe', format: 'sfx', entry: 'hello.exe', overwrite: true }, exec)
  check('SFX default description', repack.includes('artifact_pack · sfx'))
  const stageLeftovers = (await fs.readdir(workspace)).filter((name) => name.startsWith('.artifact-packer-stage-'))
  check('SFX staging cleaned', stageLeftovers.length === 0, stageLeftovers.join(','))
} else {
  console.log('SKIP SFX tests (bundled Windows tools not available on this platform)')
}

async function callRoute(method, body, peer = { principal: { kind: 'owner' } }) {
  const chunks = body === undefined ? [] : [Buffer.from(JSON.stringify(body), 'utf8')]
  const req = { method, async *[Symbol.asyncIterator]() { for (const chunk of chunks) yield chunk }, destroy() {} }
  let status = 0
  const headers = {}
  let payload = ''
  const res = { set statusCode(value) { status = value }, get statusCode() { return status }, setHeader(key, value) { headers[key] = value }, end(text = '') { payload += text } }
  await routes[0].handler(req, res, peer)
  let data = null
  try { data = JSON.parse(payload) } catch {}
  return { status, headers, data }
}
const routePack = await callRoute('POST', { action: 'pack', path: 'src/site', output: 'dist/route.zip', format: 'zip' })
check('route pack', routePack.status === 200 && routePack.data?.ok === true && routePack.data?.format === 'zip', JSON.stringify(routePack.data).slice(0, 120))
const routeInfo = await callRoute('POST', { action: 'info', path: 'dist/route.zip', limit: 5 })
check('route info', routeInfo.status === 200 && routeInfo.data?.total_entries === 3)
const denied = await callRoute('POST', { action: 'info', path: 'dist/route.zip' }, { principal: { kind: 'anonymous' } })
check('route denies non-owner', denied.status === 403)
const get = await callRoute('GET')
check('route GET 405', get.status === 405 && get.headers.allow === 'POST')
const badAction = await callRoute('POST', { action: 'bad' })
check('route bad action 400', badAction.status === 400)

const cmdInfo = await commands[0].handler({ rawInput: ' info dist/site.zip', signal: new AbortController().signal })
check('command info', cmdInfo.kind === 'success' && cmdInfo.text.includes('artifact_info · zip'))
const cmdZip = await commands[0].handler({ rawInput: ' zip src/site dist/cli.zip', signal: new AbortController().signal })
check('command pack zip', cmdZip.kind === 'success' && cmdZip.text.includes('dist/cli.zip'))
const directRuntime = mod.__test.createRuntime({ projectRoot: workspace })
const direct = await directRuntime.packOf({ path: 'src/site', output: 'dist/direct.zip', format: 'zip' }, workspace)
check('direct runtime pack', direct.ok === true && direct.entry_count === 3)

const dynamicTools = []
const dynamicRoutes = []
const dynamicCtx = {
  effect(fn) { return fn() },
  tools: { register(item) { dynamicTools.push(item); return () => {} } },
  workingDirectory: { async ensure() { return workspace } },
  agents: { get() { return {} }, list() { return [] } },
  inject(deps, cb) {
    if (deps.includes('webServer')) cb({ effect(fn) { fn() }, webServer: { register(route) { dynamicRoutes.push(route); return () => {} } } })
    if (deps.includes('commands')) cb({ effect(fn) { fn() }, commands: { register() { return () => {} } } })
  },
}
mod.apply(dynamicCtx, {})
const dynamicPack = await dynamicTools.find((item) => item.name === 'artifact_pack').execute({ path: 'src/site', output: 'dist/dynamic.zip', format: 'zip' }, { signal: new AbortController().signal, agent: {} })
check('dynamic workspace tool', dynamicPack.includes('dist/dynamic.zip'))

await fs.rm(workspace, { recursive: true, force: true })
const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
