import path from 'node:path'
import { promises as fs } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { __test } from '../index.js'
import { parseZip } from '../lib/zip.js'

const packageRoot = fileURLToPath(new URL('..', import.meta.url))
const workspace = await fs.mkdtemp(path.join(packageRoot, '.test-'))
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }
try {
  await fs.mkdir(path.join(workspace, 'src', 'sub'), { recursive: true })
  await fs.writeFile(path.join(workspace, 'src', 'note.txt'), 'hello package\n')
  await fs.writeFile(path.join(workspace, 'src', 'sub', 'data.bin'), Buffer.from([0, 1, 2, 3]))
  await fs.mkdir(path.join(workspace, 'src', 'node_modules'), { recursive: true })
  await fs.writeFile(path.join(workspace, 'src', 'node_modules', 'skip.txt'), 'skip\n')
  const runtime = __test.createRuntime({ projectRoot: workspace })
  check('runtime tool definitions', runtime.toolDefinitions.map((item) => item.name).join(',') === 'artifact_pack,artifact_info')
  const packed = await runtime.packOf({ path: 'src', format: 'zip', output: 'dist/pkg.zip' }, workspace)
  check('ZIP pack', packed.ok === true && packed.format === 'zip' && packed.entry_count === 2 && packed.sha256.length === 64)
  const zipped = await fs.readFile(path.join(workspace, 'dist/pkg.zip'))
  const parsed = parseZip(zipped)
  check('ZIP contents', parsed.entries.map((entry) => entry.name).join(',') === 'note.txt,sub/data.bin')
  const info = await runtime.infoOf({ path: 'dist/pkg.zip', limit: 10 }, workspace)
  check('ZIP info', info.ok === true && info.format === 'zip' && info.total_entries === 2 && info.entries.length === 2)
  const sfxTools = process.platform === 'win32'
    && await fs.stat(path.join(packageRoot, 'tools/win32/sfxpack.exe')).then(() => true, () => false)
  if (sfxTools) {
    const sfx = await runtime.packOf({ path: 'src', format: 'sfx', output: 'dist/pkg.exe', entry: 'note.txt', description: 'package smoke' }, workspace)
    check('SFX pack', sfx.ok === true && sfx.format === 'sfx' && sfx.entry === 'note.txt' && sfx.description === 'package smoke')
    const sfxInfo = await runtime.infoOf({ path: 'dist/pkg.exe', limit: 10 }, workspace)
    check('SFX info', sfxInfo.ok === true && sfxInfo.format === 'sfx' && sfxInfo.sfx?.entry === 'note.txt' && sfxInfo.sfx?.description === 'package smoke' && sfxInfo.total_entries === 2)
  } else {
    console.log('SKIP SFX package smoke (no bundled win32 tools)')
  }
} finally {
  await fs.rm(workspace, { recursive: true, force: true })
}
const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
