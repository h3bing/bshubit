import path from 'node:path'
import { promises as fs } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { __test } from '../index.js'
import { matchesImageMagic } from '../lib/formats.js'

const packageRoot = fileURLToPath(new URL('..', import.meta.url))
const workspace = await fs.mkdtemp(path.join(packageRoot, '.test-'))
const originalCwd = process.cwd()
process.chdir(workspace)
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }
try {
  await fs.writeFile(path.join(workspace, 'sample.md'), '# Package canvas\n\nHello **doc2canvas**.\n\n| A | B |\n|---|---|\n| 1 | 2 |\n')
  const runtime = __test.createRuntime({ projectRoot: workspace, timeoutMs: 120000 })
  check('runtime tools', runtime.toolDefinitions.map((item) => item.name).join(',') === 'doc2canvas_render,doc2canvas_pdf,doc2canvas_formats')
  const png = await runtime.renderOf({ path: 'sample.md', to: 'png', width: 640, include_base64: true }, workspace)
  const pngBytes = await fs.readFile(path.join(workspace, ...png.output.split('/')))
  check('package PNG render', png.ok === true && png.image.format === 'png' && png.image.width === 640 && png.image.height > 0 && matchesImageMagic(pngBytes, 'png') && png.base64.length > 0)
  const jpeg = await runtime.renderOf({ path: 'sample.md', to: 'jpeg', width: 500, output: 'out/sample.jpg' }, workspace)
  const jpegBytes = await fs.readFile(path.join(workspace, 'out/sample.jpg'))
  check('package JPEG render', jpeg.ok === true && jpeg.image.format === 'jpeg' && jpeg.image.width === 500 && matchesImageMagic(jpegBytes, 'jpeg'))
  const pdf = await runtime.pdfOf({ path: 'sample.md', output: 'out/sample.pdf' }, workspace)
  const pdfBytes = await fs.readFile(path.join(workspace, 'out/sample.pdf'))
  check('package PDF export', pdf.ok === true && pdf.pdf.bytes === pdfBytes.length && pdfBytes.subarray(0, 5).toString('latin1') === '%PDF-')
  const formats = await runtime.formatsOf()
  check('package formats', formats.ok === true && formats.count === 58 && formats.image_formats.length === 6 && formats.pdf_export === true)
  const settings = await runtime.settingsOf()
  check('package settings', settings.ok === true && settings.defaults.imageFormat === 'png' && settings.defaults.width === 800 && settings.bounds.width.max === 4096 && settings.bounds.height.max === 20000)
} finally {
  process.chdir(originalCwd)
  await fs.rm(workspace, { recursive: true, force: true })
}
const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
