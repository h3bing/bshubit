import path from 'node:path'
import { promises as fs } from 'node:fs'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { matchesImageMagic } from '../lib/formats.js'

const repoRoot = fileURLToPath(new URL('../../..', import.meta.url))
const bundleRoot = fileURLToPath(new URL('..', import.meta.url))
const fixtures = fileURLToPath(new URL('./fixtures', import.meta.url))
const workspace = path.join(repoRoot, '.temp', `doc2canvas-test-${process.pid}-${Date.now()}`)
await fs.mkdir(path.join(workspace, 'docs'), { recursive: true })
const originalCwd = process.cwd()
process.chdir(workspace)
const mod = await import(pathToFileURL(path.join(bundleRoot, 'index.js')).href)
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }

for (const name of ['rich.docx', 'rich.pdf', 'multi.xlsx', 'shapes.pptx']) await fs.copyFile(path.join(fixtures, name), path.join(workspace, 'docs', name))
await fs.writeFile(path.join(workspace, 'docs', 'simple.md'), '# Simple canvas\n\nHello **world** and [link](https://example.com).\n\n- one\n- two\n\n| A | B |\n|---|---|\n| 1 | 2 |\n')
await fs.writeFile(path.join(workspace, 'docs', 'blob.bin'), 'not a known document')
await fs.writeFile(path.join(workspace, 'docs', 'simple.svg'), '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120"><rect width="120" height="120" fill="#336699"/><circle cx="130" cy="60" r="45" fill="#ee8844"/></svg>')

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
mod.apply(ctx, { projectRoot: workspace, maxFileBytes: 24 * 1024 * 1024, timeoutMs: 120000 })
const tool = (name) => tools.find((item) => item.name === name)
const exec = { signal: new AbortController().signal }
const runtime = mod.__test.createRuntime({ projectRoot: workspace, timeoutMs: 120000 })
const serverSettings = await runtime.settingsOf()
check('settings defaults and bounds', serverSettings.ok === true && serverSettings.defaults.imageFormat === 'png' && serverSettings.defaults.width === 800 && serverSettings.defaults.height === 6000 && serverSettings.defaults.body_size === 16 && serverSettings.bounds.width.max === 4096 && serverSettings.bounds.height.max === 20000 && serverSettings.font.endsWith('LXGWWenKai-Regular.ttf'), `${serverSettings.defaults.width}x${serverSettings.defaults.height}`)

check('tools registered', tools.map((item) => item.name).join(',') === 'doc2canvas_render,doc2canvas_pdf,doc2canvas_formats')
check('route registered', routes.length === 1 && routes[0].path === '/api/bshubit/doc2canvas' && routes[0].auth === 'required')
check('command registered', commands.length === 1 && commands[0].name === 'doc2canvas')

const formatResults = []
for (const format of ['png', 'jpeg', 'gif', 'bmp', 'tiff', 'pnm']) {
  const result = await runtime.renderOf({ path: 'docs/simple.md', to: format, width: 500 }, workspace)
  const bytes = await fs.readFile(path.join(workspace, ...result.output.split('/')))
  formatResults.push({ format, result, ok: result.ok === true && result.image.format === format && result.image.width === 500 && result.image.height > 0 && matchesImageMagic(bytes, format) && bytes.length === result.image.bytes })
  check(`${format} render`, formatResults.at(-1).ok, `${result.image?.width}x${result.image?.height} ${bytes.length}B ${result.output}`)
}
const jpegAlias = await runtime.renderOf({ path: 'docs/simple.md', to: 'jpg', width: 400 }, workspace)
check('jpeg alias', jpegAlias.image.format === 'jpeg' && jpegAlias.output.endsWith('.jpg') && jpegAlias.image.width === 400, jpegAlias.output)
const tiffAlias = await runtime.renderOf({ path: 'docs/simple.md', to: 'tif', width: 400 }, workspace)
check('tiff alias', tiffAlias.image.format === 'tiff' && tiffAlias.output.endsWith('.tiff'))
const pnmAlias = await runtime.renderOf({ path: 'docs/simple.md', to: 'ppm', width: 400 }, workspace)
check('pnm alias', pnmAlias.image.format === 'pnm' && pnmAlias.output.endsWith('.pnm'))

const docxJpeg = await runtime.renderOf({ path: 'docs/rich.docx', to: 'jpeg', width: 700 }, workspace)
check('DOCX -> JPEG canvas', docxJpeg.source.format === 'docx' && docxJpeg.image.format === 'jpeg' && docxJpeg.image.width === 700 && docxJpeg.image.height > 0)
const pdfJpeg = await runtime.renderOf({ path: 'docs/rich.pdf', to: 'jpeg', width: 900 }, workspace)
check('PDF -> JPEG canvas', pdfJpeg.source.format === 'pdf' && pdfJpeg.image.width === 900 && pdfJpeg.image.height > 0, `${pdfJpeg.image.width}x${pdfJpeg.image.height}`)
const xlsxPng = await runtime.renderOf({ path: 'docs/multi.xlsx', to: 'png', width: 800 }, workspace)
check('XLSX -> PNG canvas', xlsxPng.source.format === 'xlsx' && xlsxPng.image.format === 'png' && xlsxPng.image.width === 800)
const pptxGif = await runtime.renderOf({ path: 'docs/shapes.pptx', to: 'gif' }, workspace)
check('PPTX -> GIF canvas', pptxGif.source.format === 'pptx' && pptxGif.image.format === 'gif' && pptxGif.image.width > 0)
for (const format of ['jpeg', 'tiff', 'pnm']) {
  const svgResult = await runtime.renderOf({ path: 'docs/simple.svg', to: format, width: 300 }, workspace)
  const svgBytes = await fs.readFile(path.join(workspace, ...svgResult.output.split('/')))
  check(`SVG RGBA flatten -> ${format}`, svgResult.ok === true && svgResult.image.format === format && svgResult.image.width === 300 && matchesImageMagic(svgBytes, format), `${svgResult.image?.width}x${svgResult.image?.height} ${svgBytes.length}B`)
}

const toolText = await tool('doc2canvas_render').execute({ path: 'docs/simple.md', to: 'jpeg', width: 300 }, exec)
check('render tool text', toolText.includes('doc2canvas_render · jpeg') && toolText.includes('300x') && toolText.includes('sha256:'), toolText.split('\n')[0])

const tight = await runtime.renderOf({ path: 'docs/simple.md', to: 'png', width: 400, height: 1600, margin: 0, text_color: '#FF0000', page_bg: '#EEEEEE' }, workspace)
const loose = await runtime.renderOf({ path: 'docs/simple.md', to: 'png', width: 400, height: 1600, margin: 120, text_color: '#000000', page_bg: '#FFFFFF' }, workspace)
check('style parameters change output', tight.ok === true && loose.ok === true && tight.image.sha256 !== loose.image.sha256 && loose.image.height > tight.image.height, `${tight.image.height}px vs ${loose.image.height}px`)
const styledFont = await runtime.renderOf({ path: 'docs/simple.md', to: 'png', width: 320, font: 'tools/resource/LXGWWenKai-Regular.ttf', body_size: 20, line_height: 180, h1: 40, text_color: '112233', code_bg: '#FFFFFF' }, workspace)
check('relative font and typography/color params', styledFont.ok === true && styledFont.image.width === 320, `${styledFont.image.width}x${styledFont.image.height}`)
let badColor = ''
try { await runtime.renderOf({ path: 'docs/simple.md', text_color: 'blue' }, workspace) } catch (error) { badColor = error.message }
check('invalid color rejected', badColor.includes('invalid color'), badColor)
let badWidth = ''
try { await runtime.renderOf({ path: 'docs/simple.md', width: 99999 }, workspace) } catch (error) { badWidth = error.message }
check('width range enforced', badWidth.includes('between'), badWidth)
let badFont = ''
try { await runtime.renderOf({ path: 'docs/simple.md', font: 'docs/missing.ttf' }, workspace) } catch (error) { badFont = error.message }
check('missing font rejected', badFont.includes('font file not found'), badFont)
let externalFont = ''
try { await runtime.renderOf({ path: 'docs/simple.md', font: path.join(repoRoot, 'resource', 'LXGWWenKai-Regular.ttf') }, workspace) } catch (error) { externalFont = error.message }
check('external absolute font blocked by default', externalFont.includes('allowExternalFonts'), externalFont)
const externalRuntime = mod.__test.createRuntime({ projectRoot: workspace, timeoutMs: 120000, allowExternalFonts: true })
const externalRender = await externalRuntime.renderOf({ path: 'docs/simple.md', font: path.join(repoRoot, 'resource', 'LXGWWenKai-Regular.ttf'), width: 300 }, workspace)
check('external absolute font allowed by config', externalRender.ok === true && externalRender.image.width === 300)

const configuredRuntime = mod.__test.createRuntime({ projectRoot: workspace, timeoutMs: 120000, defaultImageFormat: 'jpeg', width: 420, height: 900, margin: 10, textColor: '#112233', maxWidth: 1024, maxHeight: 1024 })
const configuredSettings = configuredRuntime.settingsOf()
check('config overrides defaults', configuredSettings.defaults.imageFormat === 'jpeg' && configuredSettings.defaults.width === 420 && configuredSettings.defaults.margin === 10 && configuredSettings.defaults.text_color === '#112233' && configuredSettings.bounds.width.max === 1024, `${configuredSettings.defaults.imageFormat} ${configuredSettings.defaults.width}x${configuredSettings.defaults.height}`)
const configuredRender = await configuredRuntime.renderOf({ path: 'docs/simple.md' }, workspace)
check('configured defaults apply', configuredRender.image.format === 'jpeg' && configuredRender.image.width === 420 && configuredRender.image.height <= 1024, `${configuredRender.image.width}x${configuredRender.image.height}`)

const styledToolText = await tool('doc2canvas_render').execute({ path: 'docs/simple.md', to: 'png', width: 360, margin: 8, body_size: 20, text_color: '#224466', font: 'tools/resource/LXGWWenKai-Regular.ttf' }, exec)
check('render tool style options', styledToolText.includes('doc2canvas_render · png') && styledToolText.includes('360x'), styledToolText.split('\n')[0])

const customOut = await runtime.renderOf({ path: 'docs/simple.md', to: 'png', output: 'out/custom.png', width: 320 }, workspace)
const customBytes = await fs.readFile(path.join(workspace, 'out/custom.png'))
check('custom output', customOut.output === 'out/custom.png' && customOut.image.width === 320 && matchesImageMagic(customBytes, 'png'))
let existsError = ''
try { await runtime.renderOf({ path: 'docs/simple.md', to: 'png', output: 'out/custom.png', width: 320 }, workspace) } catch (error) { existsError = error.message }
check('custom output overwrite rejected', existsError.includes('output already exists'), existsError)
const overwrite = await runtime.renderOf({ path: 'docs/simple.md', to: 'png', output: 'out/custom.png', width: 320, overwrite: true }, workspace)
check('custom output overwrite allowed', overwrite.ok === true)
let wrongExt = ''
try { await runtime.renderOf({ path: 'docs/simple.md', to: 'jpeg', output: 'out/wrong.png' }, workspace) } catch (error) { wrongExt = error.message }
check('output extension matches format', wrongExt.includes('output extension must match jpeg'), wrongExt)
let badImage = ''
try { await runtime.renderOf({ path: 'docs/simple.md', to: 'webp' }, workspace) } catch (error) { badImage = error.message }
check('webp rejected', badImage.includes('unsupported image format'), badImage)
let badSource = ''
try { await runtime.renderOf({ path: 'docs/blob.bin' }, workspace) } catch (error) { badSource = error.message }
check('unknown source format rejected', badSource.includes('cannot determine document format'), badSource)

const pdf = await runtime.pdfOf({ path: 'docs/rich.docx', output: 'out/rich.pdf' }, workspace)
const pdfBytes = await fs.readFile(path.join(workspace, 'out/rich.pdf'))
check('PDF export from DOCX', pdf.ok === true && pdf.source.format === 'docx' && pdf.pdf.bytes === pdfBytes.length && pdfBytes.subarray(0, 5).toString('latin1') === '%PDF-', `${pdf.pdf?.bytes}B`)
const pdfMd = await runtime.pdfOf({ path: 'docs/simple.md', output: 'out/simple.pdf' }, workspace)
check('PDF export from Markdown', pdfMd.ok === true && await fs.stat(path.join(workspace, 'out/simple.pdf')).then(() => true, () => false))
let pdfExists = ''
try { await runtime.pdfOf({ path: 'docs/simple.md', output: 'out/simple.pdf' }, workspace) } catch (error) { pdfExists = error.message }
check('PDF overwrite rejected', pdfExists.includes('output already exists'), pdfExists)
const pdfOverwrite = await runtime.pdfOf({ path: 'docs/simple.md', output: 'out/simple.pdf', overwrite: true }, workspace)
check('PDF overwrite allowed', pdfOverwrite.ok === true)
let pdfSelf = ''
try { await runtime.pdfOf({ path: 'docs/rich.pdf' }, workspace) } catch (error) { pdfSelf = error.message }
check('PDF default refuses source overwrite', pdfSelf.includes('must not overwrite the input document'), pdfSelf)
const pdfTool = await tool('doc2canvas_pdf').execute({ path: 'docs/shapes.pptx', output: 'out/shapes.pdf' }, exec)
check('PDF tool text', pdfTool.includes('doc2canvas_pdf · out/shapes.pdf') && pdfTool.includes('sha256:'), pdfTool.split('\n')[0])

const formatsText = await tool('doc2canvas_formats').execute({}, exec)
const formats = JSON.parse(formatsText)
check('formats tool', formats.ok === true && formats.count === 58 && formats.image_formats.map((item) => item.format).join(',') === 'png,jpeg,gif,bmp,tiff,pnm' && formats.pdf_export === true && formats.formats.includes('docx'))
const gifInfo = await runtime.formatsOf()
check('formats direct', gifInfo.image_aliases.jpg === 'jpeg' && gifInfo.formats.includes('pdf'))

let inputEscape = ''
try { await runtime.renderOf({ path: '../outside.pdf' }, workspace) } catch (error) { inputEscape = error.message }
check('input escape rejected', inputEscape.includes('project root'), inputEscape)
let outputEscape = ''
try { await runtime.renderOf({ path: 'docs/simple.md', output: '../outside.png' }, workspace) } catch (error) { outputEscape = error.message }
check('output escape rejected', outputEscape.includes('project root'), outputEscape)
const escaped = mod.__test.createRuntime({ projectRoot: workspace, renderDir: '..' })
let renderDirEscape = ''
try { await escaped.renderOf({ path: 'docs/simple.md' }, workspace) } catch (error) { renderDirEscape = error.message }
check('renderDir escape rejected', renderDirEscape.includes('renderDir'), renderDirEscape)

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
const routeRender = await callRoute('POST', { action: 'render', path: 'docs/simple.md', to: 'png', width: 640, include_base64: true })
check('route render base64', routeRender.status === 200 && routeRender.data?.image?.format === 'png' && routeRender.data?.image?.width === 640 && routeRender.data?.base64?.length > 0)
const routePdf = await callRoute('POST', { action: 'pdf', path: 'docs/simple.md', output: 'out/route.pdf' })
check('route pdf', routePdf.status === 200 && routePdf.data?.output === 'out/route.pdf' && routePdf.data?.pdf?.bytes > 0)
const routeFormats = await callRoute('POST', { action: 'formats' })
check('route formats', routeFormats.status === 200 && routeFormats.data?.count === 58)
const routeSettings = await callRoute('POST', { action: 'settings' })
check('route settings', routeSettings.status === 200 && routeSettings.data?.defaults?.imageFormat === 'png' && routeSettings.data?.bounds?.width?.max === 4096 && routeSettings.data?.render_dir === '.temp/dsh-doc2canvas/render')
const routeStyle = await callRoute('POST', { action: 'render', path: 'docs/simple.md', to: 'png', width: 350, margin: 12, text_color: '#123456', include_base64: true })
check('route render style options', routeStyle.status === 200 && routeStyle.data?.image?.width === 350 && routeStyle.data?.base64?.length > 0)
const denied = await callRoute('POST', { action: 'formats' }, { principal: { kind: 'anonymous' } })
check('route denies non-owner', denied.status === 403)
const get = await callRoute('GET')
check('route GET 405', get.status === 405 && get.headers.allow === 'POST')
const badAction = await callRoute('POST', { action: 'bad' })
check('route bad action 400', badAction.status === 400)

const cmdRender = await commands[0].handler({ rawInput: ' render docs/simple.md jpeg out/cmd.jpg', signal: new AbortController().signal })
check('command render', cmdRender.kind === 'success' && cmdRender.text.includes('doc2canvas_render · jpeg') && cmdRender.text.includes('out/cmd.jpg'))
const cmdPdf = await commands[0].handler({ rawInput: ' pdf docs/simple.md out/cmd.pdf', signal: new AbortController().signal })
check('command pdf', cmdPdf.kind === 'success' && cmdPdf.text.includes('out/cmd.pdf'))
const cmdFormats = await commands[0].handler({ rawInput: ' formats', signal: new AbortController().signal })
check('command formats', cmdFormats.kind === 'success' && cmdFormats.text.includes('"count": 58'))
const cmdStyle = await commands[0].handler({ rawInput: ' render docs/simple.md png out/cmd-style.png width=360 margin=12 body_size=18 text_color=#112233', signal: new AbortController().signal })
check('command style options', cmdStyle.kind === 'success' && cmdStyle.text.includes('out/cmd-style.png'), cmdStyle.text.split('\n')[0])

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
const dynamicText = await dynamicTools.find((item) => item.name === 'doc2canvas_render').execute({ path: 'docs/simple.md', to: 'png', output: 'out/dynamic.png' }, { signal: new AbortController().signal, agent: {} })
check('dynamic workspace tool', dynamicText.includes('out/dynamic.png'))

process.chdir(originalCwd)
await fs.rm(workspace, { recursive: true, force: true })
const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
