/**
 * Doc2Canvas - Host half.
 *
 * One pipeline: 58 document formats -> unified IR -> "infinite" canvas bitmap
 * (fixed width, height grows with content) -> PNG/JPEG/GIF/BMP/TIFF/PNM, or
 * PDF through doc_pipe's PDF encoder. Powered by the bundled bshubit docmcp.
 */
import { promises as fs } from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { callDocMcp, imageContent, textContent, toolJson } from './lib/docmcp.js'
import { DOC_FORMAT_BY_EXT, IMAGE_FORMATS, IMAGE_ALIASES, normalizeSourceFormat, normalizeImageFormat, matchesImageMagic, imageDimensions } from './lib/formats.js'
import { STYLE_ARG_KEYS, colorToInt, createSettings, intInRange, normalizeColor } from './lib/settings.js'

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
    output: { schema: options.output.schema, render: (_args, value) => [{ type: 'text', text: value }] },
    async execute(args, exec) { return options.execute(args, exec) },
  }
}

export const name = 'bshubit-doc2canvas'
export const inject = ['tools', 'workingDirectory']

const ROUTE = '/api/bshubit/doc2canvas'
const ACTIONS = new Set(['render', 'pdf', 'formats', 'settings'])
const PLUGIN_ROOT = path.dirname(fileURLToPath(import.meta.url))
const MAX_FONT_BYTES = 64 * 1024 * 1024
const FONT_EXTENSIONS = new Set(['.ttf', '.otf', '.ttc'])

function pickStyleInput(source) {
  const result = {}
  for (const key of STYLE_ARG_KEYS) {
    if (source?.[key] !== undefined) result[key] = source[key]
  }
  return result
}

function normalizeStyleKey(key) {
  const normalized = String(key ?? '').trim().replace(/-/gu, '_').toLowerCase()
  const aliases = {
    fontsize: 'body_size', fontsize_: 'body_size', body: 'body_size', bodyfont: 'body_size', bodysize: 'body_size',
    lineheight: 'line_height', lh: 'line_height',
    codesize: 'code_size', codefontsize: 'code_size',
    codelineheight: 'code_line_height', codeheight: 'code_line_height',
    headingspacebefore: 'heading_space_before', spacebefore: 'heading_space_before',
    headingspaceafter: 'heading_space_after', spaceafter: 'heading_space_after',
    paragraphspace: 'paragraph_space', pspace: 'paragraph_space',
    listindent: 'list_indent', li: 'list_indent',
    quoteindent: 'quote_indent', qi: 'quote_indent',
    textcolor: 'text_color', fg: 'text_color', color: 'text_color',
    pagebg: 'page_bg', bg: 'page_bg', background: 'page_bg',
    codebg: 'code_bg', quotebar: 'quote_bar', barcolor: 'quote_bar',
  }
  if (STYLE_ARG_KEYS.includes(normalized)) return normalized
  if (aliases[normalized]) return aliases[normalized]
  const camel = normalized.replace(/_([a-z])/gu, (_m, letter) => letter.toUpperCase())
  return STYLE_ARG_KEYS.includes(camel) ? camel : ''
}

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
  return path.relative(root, target).split(path.sep).join('/') || '.'
}

function imageExtAllowed(format, ext) {
  const lower = ext.toLowerCase()
  if (format === 'jpeg') return lower === '.jpg' || lower === '.jpeg'
  if (format === 'tiff') return lower === '.tif' || lower === '.tiff'
  if (format === 'pnm') return lower === '.pnm' || lower === '.ppm' || lower === '.pgm' || lower === '.pbm'
  return lower === `.${format}`
}

function renderText(result) {
  return [
    `doc2canvas_render · ${result.image.format} · ${result.image.width}x${result.image.height} · ${result.output}`,
    `source: ${result.source.path} (${result.source.format}) · ${result.image.bytes} bytes · sha256: ${result.image.sha256}`,
  ].join('\n')
}

function pdfText(result) {
  return [
    `doc2canvas_pdf · ${result.output}`,
    `source: ${result.source.path} (${result.source.format}) · ${result.pdf.bytes} bytes · sha256: ${result.pdf.sha256}`,
  ].join('\n')
}

function createRuntime(config = {}, resolveWorkspace = async () => process.cwd()) {
  const fixedRoot = typeof config.projectRoot === 'string' && config.projectRoot.trim().length > 0 ? path.resolve(config.projectRoot) : ''
  const maxFileBytes = clampInt(config.maxFileBytes, 24 * 1024 * 1024, 64 * 1024, 32 * 1024 * 1024)
  const timeoutMs = clampInt(config.timeoutMs, 120000, 5000, 600000)
  const bshubitRoot = typeof config.bshubitRoot === 'string' && config.bshubitRoot.trim().length > 0 ? path.resolve(config.bshubitRoot) : ''
  const docmcp = typeof config.docmcp === 'string' && config.docmcp.trim().length > 0
    ? config.docmcp
    : bshubitRoot ? path.join(bshubitRoot, 'bin', process.platform === 'win32' ? 'docmcp.exe' : 'docmcp')
      : process.platform === 'win32' ? path.join(PLUGIN_ROOT, 'tools', 'win32', 'docmcp.exe') : ''
  const settings = createSettings(config)
  const renderDir = typeof config.renderDir === 'string' && config.renderDir.trim().length > 0
    ? config.renderDir
    : '.temp/dsh-doc2canvas/render'
  const allowExternalFonts = config.allowExternalFonts === true

  async function rootOf(exec, sessionId) {
    const value = fixedRoot.length > 0 ? fixedRoot : await resolveWorkspace(exec, sessionId)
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
    if (options.kind === 'file' && !info.isFile()) throw new Error(`${options.label ?? 'path'} is not a file: ${input}`)
    return { file: real, display: relPosix(root, real), size: info.size }
  }

  async function ensureDirInside(root, target) {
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
    await fs.mkdir(path.dirname(target), { recursive: true })
    const realDir = await fs.realpath(path.dirname(target))
    if (!isInside(realRoot, realDir)) throw new Error('output directory resolves outside the configured project root')
  }

  async function writeFileAtomic(root, target, data, overwrite) {
    await ensureDirInside(root, target)
    const directory = path.dirname(target)
    const base = path.basename(target)
    const temp = path.join(directory, `.${base}.tmp-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2)}`)
    let backup = ''
    try {
      await fs.writeFile(temp, data)
      const existing = await fs.stat(target).catch(() => undefined)
      if (existing && !overwrite) throw new Error(`output already exists: ${base} (set overwrite=true)`)
      if (existing) {
        backup = path.join(directory, `.${base}.bak-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2)}`)
        await fs.rename(target, backup)
      }
      try { await fs.rename(temp, target) } catch (error) {
        if (backup) { await fs.rm(target, { force: true }).catch(() => {}); await fs.rename(backup, target).catch(() => {}); backup = '' }
        throw error
      }
      if (backup) { await fs.rm(backup, { force: true }).catch(() => {}); backup = '' }
    } finally {
      await fs.rm(temp, { force: true }).catch(() => {})
      if (backup) {
        const hasTarget = await fs.stat(target).catch(() => undefined)
        if (!hasTarget) await fs.rename(backup, target).catch(() => {})
      }
    }
  }

  function sourceInfo(file, format, buffer) {
    return { path: file.display, format, bytes: file.size, sha256: sha256(buffer) }
  }

  async function resolveFont(inputFont, root) {
    const raw = typeof inputFont === 'string' && inputFont.trim().length > 0 ? inputFont.trim() : settings.defaults.font
    if (typeof raw !== 'string' || raw.length === 0) throw new Error('font path is empty')
    const candidates = []
    if (path.isAbsolute(raw)) {
      const absolute = path.resolve(raw)
      const insideRoot = isInside(root, absolute)
      const insidePlugin = isInside(PLUGIN_ROOT, absolute)
      if (!insideRoot && !insidePlugin && !allowExternalFonts) {
        throw new Error(`absolute font path must stay inside the workspace or plugin bundle; set allowExternalFonts=true to use external fonts (${raw})`)
      }
      candidates.push(absolute)
    } else {
      candidates.push(path.resolve(root, raw), path.resolve(PLUGIN_ROOT, raw))
    }
    for (const candidate of candidates) {
      const info = await fs.stat(candidate).catch(() => undefined)
      if (!info || !info.isFile()) continue
      if (!FONT_EXTENSIONS.has(path.extname(candidate).toLowerCase())) throw new Error(`font file must be .ttf, .otf or .ttc: ${raw}`)
      if (info.size > MAX_FONT_BYTES) throw new Error(`font file is too large (${info.size} > ${MAX_FONT_BYTES} bytes)`)
      if (isInside(root, candidate)) {
        const realRoot = await fs.realpath(root).catch(() => root)
        const realCandidate = await fs.realpath(candidate).catch(() => candidate)
        if (!isInside(realRoot, realCandidate)) throw new Error('font path resolves outside the configured project root')
      }
      return candidate
    }
    throw new Error(`font file not found: ${raw}`)
  }

  async function renderOf(input = {}, root) {
    const started = Date.now()
    const file = await resolvePath(input.path, root, { label: 'path', kind: 'file' })
    if (file.size > maxFileBytes) throw new Error(`file is too large (${file.size} > ${maxFileBytes} bytes)`)
    const sourceFormat = normalizeSourceFormat(file.file, input.format)
    if (!sourceFormat) throw new Error('cannot determine document format from extension; pass format (for example markdown, html, docx, pdf, xlsx, pptx, epub)')
    const requestedFormat = typeof input.to === 'string' && input.to.trim().length > 0 ? input.to : settings.defaults.imageFormat
    const imageFormat = normalizeImageFormat(requestedFormat)
    const buffer = await fs.readFile(file.file)
    const width = intInRange(input.width, settings.defaults.width, settings.bounds.width.min, settings.bounds.width.max, 'width')
    const height = intInRange(input.height, settings.defaults.height, settings.bounds.height.min, settings.bounds.height.max, 'height')
    const style = {
      margin: intInRange(input.margin, settings.defaults.margin, settings.bounds.margin.min, settings.bounds.margin.max, 'margin'),
      body_size: intInRange(input.body_size, settings.defaults.body_size, settings.bounds.body_size.min, settings.bounds.body_size.max, 'body_size'),
      line_height: intInRange(input.line_height, settings.defaults.line_height, settings.bounds.line_height.min, settings.bounds.line_height.max, 'line_height'),
      h1: intInRange(input.h1, settings.defaults.h1, settings.bounds.h1.min, settings.bounds.h1.max, 'h1'),
      h2: intInRange(input.h2, settings.defaults.h2, settings.bounds.h2.min, settings.bounds.h2.max, 'h2'),
      h3: intInRange(input.h3, settings.defaults.h3, settings.bounds.h3.min, settings.bounds.h3.max, 'h3'),
      code_size: intInRange(input.code_size, settings.defaults.code_size, settings.bounds.code_size.min, settings.bounds.code_size.max, 'code_size'),
      code_line_height: intInRange(input.code_line_height, settings.defaults.code_line_height, settings.bounds.code_line_height.min, settings.bounds.code_line_height.max, 'code_line_height'),
      heading_space_before: intInRange(input.heading_space_before, settings.defaults.heading_space_before, settings.bounds.heading_space_before.min, settings.bounds.heading_space_before.max, 'heading_space_before'),
      heading_space_after: intInRange(input.heading_space_after, settings.defaults.heading_space_after, settings.bounds.heading_space_after.min, settings.bounds.heading_space_after.max, 'heading_space_after'),
      paragraph_space: intInRange(input.paragraph_space, settings.defaults.paragraph_space, settings.bounds.paragraph_space.min, settings.bounds.paragraph_space.max, 'paragraph_space'),
      list_indent: intInRange(input.list_indent, settings.defaults.list_indent, settings.bounds.list_indent.min, settings.bounds.list_indent.max, 'list_indent'),
      quote_indent: intInRange(input.quote_indent, settings.defaults.quote_indent, settings.bounds.quote_indent.min, settings.bounds.quote_indent.max, 'quote_indent'),
      text_color: normalizeColor(input.text_color, settings.defaults.text_color),
      page_bg: normalizeColor(input.page_bg, settings.defaults.page_bg),
      code_bg: normalizeColor(input.code_bg, settings.defaults.code_bg),
      quote_bar: normalizeColor(input.quote_bar, settings.defaults.quote_bar),
    }
    const fontPath = await resolveFont(input.font, root)
    const args = {
      from: sourceFormat,
      content_b64: buffer.toString('base64'),
      format: imageFormat.format,
      w: width,
      h: height,
      font: fontPath,
      margin: style.margin,
      body_size: style.body_size,
      line_height: style.line_height,
      h1: style.h1,
      h2: style.h2,
      h3: style.h3,
      code_size: style.code_size,
      code_line_height: style.code_line_height,
      heading_space_before: style.heading_space_before,
      heading_space_after: style.heading_space_after,
      paragraph_space: style.paragraph_space,
      list_indent: style.list_indent,
      quote_indent: style.quote_indent,
      text_color: colorToInt(style.text_color),
      page_bg: colorToInt(style.page_bg),
      code_bg: colorToInt(style.code_bg),
      quote_bar: colorToInt(style.quote_bar),
    }
    const response = await callDocMcp(docmcp, 'render', args, { timeoutMs })
    const image = imageContent(response)
    if (!image) throw new Error(`docmcp did not return an image: ${textContent(response).slice(0, 200)}`)
    if (!matchesImageMagic(image.data, imageFormat.format)) throw new Error(`docmcp returned data that is not ${imageFormat.format}`)
    const dimensions = imageDimensions(image.data, imageFormat.format)
    if (dimensions.width <= 0 || dimensions.height <= 0) throw new Error(`could not determine rendered ${imageFormat.format} dimensions`)

    const renderRoot = path.resolve(root, renderDir)
    if (!isInside(root, renderRoot)) throw new Error('renderDir must stay inside the configured project root')
    const customOutput = typeof input.output === 'string' && input.output.trim().length > 0
    let output
    if (customOutput) {
      output = path.isAbsolute(input.output) ? path.resolve(input.output) : path.resolve(root, input.output)
      if (!isInside(root, output)) throw new Error('output must stay inside the configured project root')
      if (!imageExtAllowed(imageFormat.format, path.extname(output))) throw new Error(`output extension must match ${imageFormat.format} (${imageFormat.ext})`)
      if (await fs.stat(output).catch(() => undefined) && input.overwrite !== true) throw new Error('output already exists (set overwrite=true)')
    } else {
      const base = path.basename(file.file, path.extname(file.file)).replace(/[^A-Za-z0-9._-]/gu, '_')
      const hashInput = JSON.stringify({ file: file.display, format: imageFormat.format, width, height, font: fontPath, ...style })
      const hash = crypto.createHash('sha1').update(hashInput).digest('hex').slice(0, 8)
      output = path.join(renderRoot, `${base}-${hash}${imageFormat.ext}`)
    }
    await writeFileAtomic(root, output, image.data, customOutput ? input.overwrite === true : true)
    return {
      ok: true,
      schema: 'bshubit.doc2canvas/v1',
      source: sourceInfo(file, sourceFormat, buffer),
      image: {
        format: imageFormat.format,
        mime: imageFormat.mime,
        width: dimensions.width,
        height: dimensions.height,
        bytes: image.data.length,
        sha256: sha256(image.data),
      },
      output: relPosix(root, output),
      base64: input.include_base64 === true ? image.data.toString('base64') : undefined,
      elapsed_ms: Date.now() - started,
    }
  }

  async function pdfOf(input = {}, root) {
    const started = Date.now()
    const file = await resolvePath(input.path, root, { label: 'path', kind: 'file' })
    if (file.size > maxFileBytes) throw new Error(`file is too large (${file.size} > ${maxFileBytes} bytes)`)
    const sourceFormat = normalizeSourceFormat(file.file, input.format)
    if (!sourceFormat) throw new Error('cannot determine document format from extension; pass format')
    let output
    if (typeof input.output === 'string' && input.output.trim().length > 0) {
      output = path.isAbsolute(input.output) ? path.resolve(input.output) : path.resolve(root, input.output)
    } else {
      output = path.join(path.dirname(file.file), `${path.basename(file.file, path.extname(file.file))}.pdf`)
    }
    if (!isInside(root, output)) throw new Error('output must stay inside the configured project root')
    if (samePath(output, file.file)) throw new Error('output must not overwrite the input document')
    if (path.extname(output).toLowerCase() !== '.pdf') throw new Error('PDF output must use a .pdf filename')
    if (await fs.stat(output).catch(() => undefined) && input.overwrite !== true) throw new Error('output already exists (set overwrite=true)')
    await ensureDirInside(root, output)
    const directory = path.dirname(output)
    const base = path.basename(output)
    const temp = path.join(directory, `.${base}.tmp-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2)}`)
    const buffer = await fs.readFile(file.file)
    try {
      const result = await callDocMcp(docmcp, 'convert', { from: sourceFormat, to: 'pdf', content_b64: buffer.toString('base64'), out: temp }, { timeoutMs })
      const payload = toolJson(result)
      if (payload?.ok !== true) throw new Error(payload?.error || 'docmcp PDF export returned an error')
      const pdf = await fs.readFile(temp)
      if (pdf.subarray(0, 5).toString('latin1') !== '%PDF-') throw new Error('docmcp did not produce a PDF')
      let backup = ''
      const existing = await fs.stat(output).catch(() => undefined)
      if (existing) {
        backup = path.join(directory, `.${base}.bak-${process.pid}-${Date.now()}-${Math.random().toString(16).slice(2)}`)
        await fs.rename(output, backup)
      }
      try { await fs.rename(temp, output) } catch (error) {
        if (backup) { await fs.rm(output, { force: true }).catch(() => {}); await fs.rename(backup, output).catch(() => {}); backup = '' }
        throw error
      }
      if (backup) { await fs.rm(backup, { force: true }).catch(() => {}); backup = '' }
      return {
        ok: true,
        schema: 'bshubit.doc2canvas/v1',
        source: sourceInfo(file, sourceFormat, buffer),
        pdf: { bytes: pdf.length, sha256: sha256(pdf) },
        output: relPosix(root, output),
        elapsed_ms: Date.now() - started,
      }
    } finally {
      await fs.rm(temp, { force: true }).catch(() => {})
    }
  }

  async function formatsOf() {
    const result = await callDocMcp(docmcp, 'formats', {}, { timeoutMs })
    const payload = toolJson(result)
    if (payload?.ok !== true) throw new Error(payload?.error || 'docmcp formats returned an error')
    return {
      ok: true,
      schema: 'bshubit.doc2canvas/v1',
      count: payload.count,
      formats: payload.formats,
      cores: payload.cores,
      image_formats: [...IMAGE_FORMATS.values()].map((entry) => ({ format: entry.format, ext: entry.ext, mime: entry.mime })),
      image_aliases: Object.fromEntries(IMAGE_ALIASES),
      pdf_export: true,
      defaults: settings.defaults,
      bounds: settings.bounds,
    }
  }

  function settingsOf() {
    return {
      ok: true,
      schema: 'bshubit.doc2canvas/v1',
      defaults: settings.defaults,
      bounds: settings.bounds,
      image_formats: [...IMAGE_FORMATS.values()].map((entry) => ({ format: entry.format, ext: entry.ext, mime: entry.mime })),
      image_aliases: Object.fromEntries(IMAGE_ALIASES),
      font: settings.defaults.font,
      render_dir: renderDir,
      max_file_bytes: maxFileBytes,
      timeout_ms: timeoutMs,
    }
  }

  const toolDefinitions = [
    defineTool({
      name: 'doc2canvas_render',
      description: 'Render a workspace document through bshubit doc_pipe IR onto the infinite canvas bitmap (fixed width, height grows with content) and export an image. Supports 58 input formats and PNG/JPEG/GIF/BMP/TIFF/PNM output with configurable canvas width/height, font, page margin, typography sizes/spacing and colors. Writes inside the workspace (default renderDir .temp/dsh-doc2canvas/render) and returns the path, dimensions, bytes and SHA-256; read-only for the source. Use doc2canvas_pdf for PDF export.',
      parameters: {
        path: { type: 'string', required: true, description: 'Document path relative to the workspace (for example "report.pdf" or "docs/spec.docx").' },
        to: { type: 'string', description: `Image output format: png, jpeg (alias jpg), gif, bmp, tiff or pnm. Default: ${settings.defaults.imageFormat}.` },
        width: { type: 'number', description: `Canvas width in pixels (${settings.bounds.width.min}..${settings.bounds.width.max}, default ${settings.defaults.width}).` },
        height: { type: 'number', description: `Canvas maximum height in pixels (${settings.bounds.height.min}..${settings.bounds.height.max}, default ${settings.defaults.height}). Lower values bound output size and memory.` },
        output: { type: 'string', description: 'Optional output image path relative to the workspace. Existing output is rejected unless overwrite=true.' },
        format: { type: 'string', description: 'Optional source document format override (same names as doc_formats, e.g. pdf, docx, markdown).' },
        overwrite: { type: 'boolean', description: 'Overwrite an existing custom output file (default false).' },
        font: { type: 'string', description: 'Optional font file path (.ttf/.otf/.ttc), absolute or relative to the workspace or plugin bundle. Defaults to the bundled LXGWWenKai font or the plugin font config.' },
        margin: { type: 'number', description: `Page margin in pixels (${settings.bounds.margin.min}..${settings.bounds.margin.max}, default ${settings.defaults.margin}).` },
        body_size: { type: 'number', description: `Body text size in pixels (${settings.bounds.body_size.min}..${settings.bounds.body_size.max}, default ${settings.defaults.body_size}).` },
        line_height: { type: 'number', description: `Body line height percentage (${settings.bounds.line_height.min}..${settings.bounds.line_height.max}, default ${settings.defaults.line_height}).` },
        h1: { type: 'number', description: `H1 size in pixels (${settings.bounds.h1.min}..${settings.bounds.h1.max}, default ${settings.defaults.h1}).` },
        h2: { type: 'number', description: `H2 size in pixels (${settings.bounds.h2.min}..${settings.bounds.h2.max}, default ${settings.defaults.h2}).` },
        h3: { type: 'number', description: `H3 size in pixels (${settings.bounds.h3.min}..${settings.bounds.h3.max}, default ${settings.defaults.h3}).` },
        code_size: { type: 'number', description: `Code text size in pixels (${settings.bounds.code_size.min}..${settings.bounds.code_size.max}, default ${settings.defaults.code_size}).` },
        code_line_height: { type: 'number', description: `Code line height percentage (${settings.bounds.code_line_height.min}..${settings.bounds.code_line_height.max}, default ${settings.defaults.code_line_height}).` },
        heading_space_before: { type: 'number', description: `Heading space before in pixels (${settings.bounds.heading_space_before.min}..${settings.bounds.heading_space_before.max}, default ${settings.defaults.heading_space_before}).` },
        heading_space_after: { type: 'number', description: `Heading space after in pixels (${settings.bounds.heading_space_after.min}..${settings.bounds.heading_space_after.max}, default ${settings.defaults.heading_space_after}).` },
        paragraph_space: { type: 'number', description: `Paragraph space after in pixels (${settings.bounds.paragraph_space.min}..${settings.bounds.paragraph_space.max}, default ${settings.defaults.paragraph_space}).` },
        list_indent: { type: 'number', description: `List indent in pixels (${settings.bounds.list_indent.min}..${settings.bounds.list_indent.max}, default ${settings.defaults.list_indent}).` },
        quote_indent: { type: 'number', description: `Quote indent in pixels (${settings.bounds.quote_indent.min}..${settings.bounds.quote_indent.max}, default ${settings.defaults.quote_indent}).` },
        text_color: { type: 'string', description: `Text color as #RRGGBB or 0xRRGGBB integer (default ${settings.defaults.text_color}).` },
        page_bg: { type: 'string', description: `Page background as #RRGGBB or integer (default ${settings.defaults.page_bg}).` },
        code_bg: { type: 'string', description: `Code block background as #RRGGBB or integer (default ${settings.defaults.code_bg}).` },
        quote_bar: { type: 'string', description: `Quote bar color as #RRGGBB or integer (default ${settings.defaults.quote_bar}).` },
      },
      output: { schema: { type: 'string' } },
      async execute(args, exec) { return renderText(await renderOf(args, await rootOf(exec))) },
    }),
    defineTool({
      name: 'doc2canvas_pdf',
      description: 'Export a workspace document to a PDF through doc_pipe IR -> PDF encoder (multi-page, Unicode text, embedded images where supported). Supports the same 58 input formats. Writes a PDF inside the workspace; existing output is rejected unless overwrite=true. Does not execute macros or external programs.',
      parameters: {
        path: { type: 'string', required: true, description: 'Source document path relative to the workspace.' },
        output: { type: 'string', description: 'Optional PDF output path relative to the workspace (default: sibling of the source with .pdf).' },
        format: { type: 'string', description: 'Optional source format override.' },
        overwrite: { type: 'boolean', description: 'Overwrite an existing PDF (default false).' },
      },
      output: { schema: { type: 'string' } },
      async execute(args, exec) { return pdfText(await pdfOf(args, await rootOf(exec))) },
    }),
    defineTool({
      name: 'doc2canvas_formats',
      description: 'List supported document formats (bshubit doc_pipe registry with semantic cores), supported image export formats (png/jpeg/gif/bmp/tiff/pnm) and aliases, and confirm PDF export. Read-only.',
      parameters: {},
      output: { schema: { type: 'string' } },
      async execute() { return JSON.stringify(await formatsOf(), null, 2) },
    }),
  ]

  return { rootOf, renderOf, pdfOf, formatsOf, settingsOf, renderText, pdfText, toolDefinitions, maxBodyBytes: 64 * 1024, maxFileBytes }
}

export const __test = { createRuntime, imageDimensions, normalizeSourceFormat, normalizeImageFormat, createSettings }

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
    ctx.effect(() => ctx.tools.register(tool), `bshubit-doc2canvas: ${tool.name}`)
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
          if (!ACTIONS.has(action)) throw new Error('action must be render, pdf, settings or formats')
          let result
          if (action === 'render' || action === 'pdf') {
            const root = await rt.rootOf(null, typeof body.sessionId === 'string' ? body.sessionId : undefined)
            if (action === 'render') result = await rt.renderOf({ ...pickStyleInput(body), path: body.path, to: body.to, width: body.width, height: body.height, output: body.output, format: body.format, overwrite: body.overwrite, include_base64: body.include_base64 === true }, root)
            else result = await rt.pdfOf({ path: body.path, output: body.output, format: body.format, overwrite: body.overwrite }, root)
          }
          else if (action === 'settings') result = rt.settingsOf()
          else result = await rt.formatsOf()
          sendJson(res, 200, result)
        } catch (error) {
          sendJson(res, 400, { ok: false, error: messageOf(error) })
        }
      },
    }), `bshubit-doc2canvas: POST ${ROUTE}`)
  })

  ctx.inject(['commands'], (commandCtx) => {
    commandCtx.effect(() => commandCtx.commands.register({
      name: 'doc2canvas',
      description: 'Doc2Canvas: /doc2canvas render <path> [to] [output] [key=value ...] · /doc2canvas pdf <path> [output] · /doc2canvas formats',
      input: { hint: 'render <path> [png|jpeg|gif|bmp|tiff|pnm] [output] [width=800 margin=32 font=...] · pdf <path> [output] · formats' },
      async handler(invocation) {
        const usage = 'Usage: /doc2canvas render <path> [to] [output] [key=value ...] · /doc2canvas pdf <path> [output] · /doc2canvas formats'
        const match = /^\s*([a-z]+)\s*([\s\S]*)$/u.exec(invocation.rawInput ?? '')
        if (!match) return { kind: 'error', text: usage }
        const action = match[1]
        const parts = match[2].trim().split(/\s+/u).filter(Boolean)
        try {
          const root = await rt.rootOf({ agent: invocation.agent, signal: invocation.signal })
          if (action === 'formats') return { kind: 'success', text: JSON.stringify(await rt.formatsOf(), null, 2) }
          if (action === 'render') {
            const positional = []
            const style = {}
            const extra = {}
            for (const token of parts) {
              const eq = token.indexOf('=')
              if (eq <= 0) { positional.push(token); continue }
              const rawKey = token.slice(0, eq).trim().toLowerCase()
              const key = normalizeStyleKey(rawKey)
              if (key) style[key] = token.slice(eq + 1)
              else if (rawKey === 'width' || rawKey === 'height') extra[rawKey] = token.slice(eq + 1)
              else return { kind: 'error', text: `unknown render option: ${token.slice(0, eq)}` }
            }
            if (positional.length < 1 || positional.length > 3) return { kind: 'error', text: usage }
            return { kind: 'success', text: rt.renderText(await rt.renderOf({ ...extra, ...style, path: positional[0], to: positional[1], output: positional[2] }, root)) }
          }
          if (action === 'pdf') {
            if (parts.length < 1 || parts.length > 2) return { kind: 'error', text: usage }
            return { kind: 'success', text: rt.pdfText(await rt.pdfOf({ path: parts[0], output: parts[1] }, root)) }
          }
          return { kind: 'error', text: usage }
        } catch (error) {
          return { kind: 'error', text: messageOf(error) }
        }
      },
    }), 'bshubit-doc2canvas: /doc2canvas command')
  })
}
