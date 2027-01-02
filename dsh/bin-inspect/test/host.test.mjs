import path from 'node:path'
import { readFile, rm } from 'node:fs/promises'
import { fileURLToPath, pathToFileURL } from 'node:url'

const projectRoot = fileURLToPath(new URL('../../..', import.meta.url))
const fixtures = fileURLToPath(new URL('./fixtures', import.meta.url))
const relative = (file) => path.relative(projectRoot, file).split(path.sep).join('/')
const mod = await import(pathToFileURL(path.join(projectRoot, 'dsh/bin-inspect/index.js')).href)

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
mod.apply(ctx, { projectRoot, maxFileBytes: 134217728, maxScanFiles: 2000, renderDir: '.temp/dsh-bin/test-render' })
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }
const tool = (name) => tools.find((item) => item.name === name)
const exec = { signal: new AbortController().signal }

check('tools registered', tools.map((item) => item.name).join(',') === 'bin_scan,bin_info,bin_sections,bin_symbols,bin_deps,bin_strings,bin_hexdump,bin_resources,bin_render,bin_disasm,bin_verify')
check('route registered', routes.length === 1 && routes[0].path === '/api/bshubit/bin-inspect' && routes[0].auth === 'required')
check('command registered', commands.length === 1 && commands[0].name === 'bin')

const info = await tool('bin_info').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')) }, exec)
check('info PE64', info.includes('bin_info · PE64 x64 executable') && info.includes('imports=94'))
check('info platform/checksum/modules', info.includes('platform: windows') && info.includes('checksum: stored=') && info.includes('modules: '))
check('info anomalies', info.includes('anomalies: '))

const pe32Info = await tool('bin_info').execute({ path: relative(path.join(fixtures, 'pe/pe32.exe')) }, exec)
check('info PE32', pe32Info.includes('bin_info · PE32 x86 executable'), pe32Info.split('\n')[0])

const sections = await tool('bin_sections').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')) }, exec)
check('sections', sections.includes('bin_sections · 3 section(s)') && sections.includes('code'))
const symbols = await tool('bin_symbols').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')), query: 'tcc_', limit: 20 }, exec)
check('symbols filter', symbols.includes('bin_symbols · 13 symbol(s)') && symbols.includes('tcc_new'))
const deps = await tool('bin_deps').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')) }, exec)
check('deps modules', deps.includes('modules: ') && deps.includes('msvcrt.dll('))
const strings = await tool('bin_strings').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')), limit: 3 }, exec)
check('strings', strings.includes('bin_strings · 3 string(s)'))
const hexdump = await tool('bin_hexdump').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')), length: 64 }, exec)
check('hexdump', hexdump.includes('4d 5a 90 00'))
const scan = await tool('bin_scan').execute({ root: 'bin' }, exec)
check('scan', scan.includes('bshost.exe') && scan.includes('PE64') && scan.includes('recognized'))
const coffScan = await tool('bin_scan').execute({ root: 'dsh/bin-inspect/test/fixtures/synthetic' }, exec)
check('scan COFF/archive', coffScan.includes('coff.obj') && coffScan.includes('COFF64') && coffScan.includes('archive.lib') && coffScan.includes('Archive'), coffScan.split('\n').filter((line) => line.includes('coff.obj') || line.includes('archive.lib')).join(' | '))

const scanJson = JSON.parse(await tool('bin_scan').execute({ root: 'dsh/bin-inspect/test/fixtures', output: 'json', include_unknown: false }, exec))
const scanFile = (suffix) => scanJson.files.find((file) => file.path.endsWith(suffix))
check('scan JSON envelope', scanJson.ok === true && Array.isArray(scanJson.files) && scanJson.by_format && scanJson.recognized === scanJson.files.length && scanJson.total_bytes === scanJson.files.reduce((total, file) => total + file.size, 0))
check('scan PE precision', scanFile('pe/pe32.exe')?.label === 'PE32' && scanFile('pe/pe32.exe')?.bits === 32 && scanFile('pe/pe32.exe')?.machine_name === 'x86' && scanFile('pe/pe64.exe')?.label === 'PE64' && scanFile('pe/pe64.exe')?.machine_name === 'x64' && scanFile('pe/pe64.exe')?.kind === 'executable')
check('scan ELF precision', scanFile('synthetic/elf32be.elf')?.label === 'ELF32' && scanFile('synthetic/elf32be.elf')?.endian === 'BE' && scanFile('synthetic/elf64.elf')?.label === 'ELF64' && scanFile('synthetic/elf64.elf')?.endian === 'LE')
check('scan Mach-O precision', scanFile('synthetic/macho64.bin')?.label === 'Mach-O64' && scanFile('synthetic/fatmacho.bin')?.label === 'Mach-O fat×1' && scanFile('synthetic/fatmacho.bin')?.architectures === 1)
check('scan invalid/truncated status', scanFile('synthetic/truncated-elf.bin')?.status === 'truncated' && scanFile('synthetic/truncated-elf.bin')?.label === 'ELF [truncated]' && scanFile('synthetic/truncated-mz.bin')?.status === 'truncated' && scanFile('synthetic/truncated-mz.bin')?.label === 'PE [truncated]')
check('scan COFF/archive fields', scanFile('synthetic/coff.obj')?.format === 'COFF' && scanFile('synthetic/coff.obj')?.bits === 64 && scanFile('synthetic/coff.obj')?.machine_name === 'x64' && scanFile('synthetic/coff.obj')?.label === 'COFF64' && scanFile('synthetic/archive.lib')?.format === 'Archive' && scanFile('synthetic/archive.lib')?.label === 'Archive')

const scanCsvText = await tool('bin_scan').execute({ root: 'dsh/bin-inspect/test/fixtures', output: 'csv', include_unknown: false }, exec)
check('scan CSV', scanCsvText.split('\n')[0] === 'path,label,format,bits,status,size,machine,machine_name,kind,endian,architectures' && scanCsvText.includes('pe/pe32.exe,PE32,PE,32,ok,165888,332,x86,executable,LE,'), scanCsvText.split('\n')[0])

const protoExcluded = JSON.parse(await tool('bin_scan').execute({ root: 'tests/data/proto', output: 'json', include_unknown: false }, exec))
const protoIncluded = JSON.parse(await tool('bin_scan').execute({ root: 'tests/data/proto', output: 'json', include_unknown: true }, exec))
check('scan include_unknown filter', protoExcluded.count === 0 && protoExcluded.files.length === 0 && protoExcluded.scanned === 6 && protoExcluded.unknown === 6 && protoExcluded.recognized === 0 && protoIncluded.count === 6 && protoIncluded.files.every((file) => file.status === 'unknown' && file.label === 'unknown'), JSON.stringify({ excluded: protoExcluded.count, included: protoIncluded.count }))
const jpegScan = JSON.parse(await tool('bin_scan').execute({ root: 'tests/data/jpeg', output: 'json', include_unknown: false }, exec))
check('scan COFF extension gate', jpegScan.files.length === 0 && jpegScan.recognized === 0 && !jpegScan.files.some((file) => file.format === 'COFF'), JSON.stringify({ scanned: jpegScan.scanned, unknown: jpegScan.unknown, recognized: jpegScan.recognized }))
const signed = await tool('bin_info').execute({ path: relative(path.join(fixtures, 'resources/AddInUtil.exe')) }, exec)
check('info authenticode', signed.includes('authenticode: ') && signed.includes('Microsoft'))
const coffInfo = await tool('bin_info').execute({ path: relative(path.join(fixtures, 'synthetic/coff.obj')) }, exec)
check('info COFF', coffInfo.includes('bin_info · COFF64') && coffInfo.includes('symbols=1'), coffInfo.split('\n').slice(0, 8).join(' | '))
const archiveInfo = await tool('bin_info').execute({ path: relative(path.join(fixtures, 'synthetic/archive.lib')) }, exec)
check('info archive', archiveInfo.includes('archive: 1 member(s)') && archiveInfo.includes('objects=1'), archiveInfo.split('\n').slice(0, 8).join(' | '))
const disasm = await tool('bin_disasm').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')), limit: 30 }, exec)
check('disasm', disasm.includes('bin_disasm ·') && disasm.includes('(truncated)') && (disasm.includes('Disassembly') || disasm.includes('push') || disasm.includes('mov')), disasm.split('\n')[0])
const verify = await tool('bin_verify').execute({ path: relative(path.join(fixtures, 'resources/AddInUtil.exe')) }, exec)
check('verify', verify.includes('bin_verify ·') && verify.includes('status: ') && verify.includes('timestampSubject: '), verify.split('\n')[1])
const verifyUnsigned = await tool('bin_verify').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')) }, exec)
check('verify unsigned', verifyUnsigned.includes('status: NotSigned'), verifyUnsigned.split('\n')[1])

const resources = await tool('bin_resources').execute({ path: relative(path.join(fixtures, 'resources/fsquirt.exe')), type: 'dialog' }, exec)
check('resources dialog', resources.includes('bin_resources ·') && resources.includes('"items"'))
const resourcesBase64 = await tool('bin_resources').execute({ path: relative(path.join(fixtures, 'resources/cliconfg.exe')), type: 'icon', include_base64: true, max_bytes: 4096 }, exec)
check('resources base64', resourcesBase64.includes('[base64 '))

const render = await tool('bin_render').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')), mode: 'sections' }, exec)
check('render sections', render.includes('bin_render · sections') && render.includes('.png'))
const pngPath = path.join(projectRoot, render.split('\n')[1].replace('png: ', ''))
const png = await readFile(pngPath)
check('render PNG', png.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])) && png.readUInt32BE(16) === 960)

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
const r1 = await callRoute('POST', { action: 'info', path: relative(path.join(fixtures, 'pe/pe64.exe')) })
check('route info', r1.status === 200 && r1.data?.format === 'PE' && r1.data?.imports?.length === 94)
const r2 = await callRoute('POST', { action: 'resources', path: relative(path.join(fixtures, 'resources/fsquirt.exe')), type: 'dialog' })
check('route resources', r2.status === 200 && r2.data?.items?.some((item) => item.format === 'json'))
const r3 = await callRoute('POST', { action: 'render', path: relative(path.join(fixtures, 'pe/pe64.exe')), mode: 'entropy' })
check('route render', r3.status === 200 && r3.data?.width === 960 && r3.data?.base64?.length > 0)
const r6 = await callRoute('POST', { action: 'symbols', path: relative(path.join(fixtures, 'pe/pe64.exe')), query: 'tcc_', limit: 20 })
check('route symbols query', r6.status === 200 && r6.data?.total === 13 && r6.data?.symbols?.some((item) => item.name === 'tcc_new'))
const r7 = await callRoute('POST', { action: 'scan', root: 'dsh/bin-inspect/test/fixtures/synthetic', include_unknown: false })
check('route scan structured', r7.status === 200 && r7.data?.by_format && r7.data.files?.some((file) => file.path === 'coff.obj' && file.label === 'COFF64'))
const r4 = await callRoute('POST', { action: 'info', path: relative(path.join(fixtures, 'pe/pe64.exe')) }, { principal: { kind: 'anonymous' } })
check('route denies non-owner', r4.status === 403)
const r5 = await callRoute('GET')
check('route GET 405', r5.status === 405 && r5.headers.allow === 'POST')

const c1 = await commands[0].handler({ rawInput: ' info ' + relative(path.join(fixtures, 'pe/pe64.exe')), signal: new AbortController().signal })
check('command info', c1.kind === 'success' && c1.text.includes('bin_info · PE64'))

const directRuntime = mod.__test.createRuntime({ projectRoot })
const directPath = relative(path.join(fixtures, 'pe/pe64.exe'))
await directRuntime.inspect(directPath, projectRoot)
await directRuntime.inspect(directPath, projectRoot)
const cacheStats = directRuntime.cacheStats()
check('parse cache hit', cacheStats.entries === 1 && cacheStats.hits >= 1, JSON.stringify(cacheStats))

const lruRuntime = mod.__test.createRuntime({ projectRoot, cacheEntries: 2 })
const pe32Path = relative(path.join(fixtures, 'pe/pe32.exe'))
const elfPath = relative(path.join(fixtures, 'synthetic/elf64.elf'))
await lruRuntime.inspect(directPath, projectRoot)
await lruRuntime.inspect(pe32Path, projectRoot)
await lruRuntime.inspect(directPath, projectRoot)
await lruRuntime.inspect(elfPath, projectRoot)
const lruStats = lruRuntime.cacheStats()
check('parse cache LRU', lruStats.entries === 2 && lruStats.files.some((file) => file.endsWith('pe64.exe')) && lruStats.files.some((file) => file.endsWith('elf64.elf')) && !lruStats.files.some((file) => file.endsWith('pe32.exe')) && lruStats.evictions >= 1, JSON.stringify(lruStats))

const smallRuntime = mod.__test.createRuntime({ projectRoot, defaultLimit: 10 })
const deepSymbols = await smallRuntime.symbolsOf({ path: directPath, query: 'tcc_', limit: 20 }, projectRoot)
check('symbols query beyond default limit', deepSymbols.total === 13 && deepSymbols.symbols.some((item) => item.name === 'tcc_new'), `${deepSymbols.count}/${deepSymbols.total}`)

const directDisasm = await directRuntime.disasmOf({ path: directPath, limit: 30 }, projectRoot)
check('disasm early stop/bounded result', directDisasm.lines.length === 30 && directDisasm.truncated === true && !('output' in directDisasm) && typeof directDisasm.elapsed_ms === 'number', `${directDisasm.lines.length} lines, truncated=${directDisasm.truncated}`)

const escapedRenderer = mod.__test.createRuntime({ projectRoot, renderDir: '..' })
let escapedRender = ''
try { await escapedRenderer.renderOf({ path: directPath, mode: 'sections' }, projectRoot) } catch (error) { escapedRender = error.message }
check('renderDir escape rejected', escapedRender.includes('renderDir'), escapedRender)

const missingObjdump = mod.__test.createRuntime({ projectRoot, objdump: 'definitely-not-a-real-objdump.exe' })
let missingDisasm = ''
try { await missingObjdump.disasmOf({ path: directPath }, projectRoot) } catch (error) { missingDisasm = error.message }
check('missing objdump error', missingDisasm.includes('objdump failed'), missingDisasm)

const dynamicTools = []
const dynamicRoutes = []
const dynamicCtx = {
  effect(fn) { return fn() },
  tools: { register(item) { dynamicTools.push(item); return () => {} } },
  workingDirectory: { async ensure() { return projectRoot } },
  agents: { get() { return {} }, list() { return [] } },
  inject(deps, cb) {
    if (deps.includes('webServer')) cb({ effect(fn) { fn() }, webServer: { register(route) { dynamicRoutes.push(route); return () => {} } } })
    if (deps.includes('commands')) cb({ effect(fn) { fn() }, commands: { register() { return () => {} } } })
  },
}
mod.apply(dynamicCtx, { maxFileBytes: 134217728, renderDir: '.temp/dsh-bin/test-render' })
const dynamicInfo = await dynamicTools.find((item) => item.name === 'bin_info').execute({ path: relative(path.join(fixtures, 'pe/pe64.exe')) }, { signal: new AbortController().signal, agent: {} })
check('dynamic workspace tool', dynamicInfo.includes('bin_info · PE64'))
const dynamicReq = { method: 'POST', async *[Symbol.asyncIterator]() { yield Buffer.from(JSON.stringify({ action: 'info', path: relative(path.join(fixtures, 'pe/pe64.exe')), sessionId: 's1' }), 'utf8') }, destroy() {} }
let dynamicStatus = 0
let dynamicPayload = ''
const dynamicRes = { set statusCode(value) { dynamicStatus = value }, get statusCode() { return dynamicStatus }, setHeader() {}, end(text = '') { dynamicPayload += text } }
await dynamicRoutes[0].handler(dynamicReq, dynamicRes, { principal: { kind: 'owner' } })
check('dynamic workspace route', dynamicStatus === 200 && JSON.parse(dynamicPayload).format === 'PE')

await rm(path.join(projectRoot, '.temp/dsh-bin/test-render'), { recursive: true, force: true })
const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
