import path from 'node:path'

export const DOC_FORMAT_BY_EXT = new Map([
  ['.md', 'markdown'], ['.markdown', 'markdown'], ['.html', 'html'], ['.htm', 'html'], ['.xhtml', 'xhtml'],
  ['.txt', 'txt'], ['.text', 'txt'], ['.csv', 'csv'], ['.tsv', 'tsv'], ['.json', 'json'], ['.jsonc', 'jsonc'],
  ['.json5', 'json5'], ['.geojson', 'geojson'], ['.yaml', 'yaml'], ['.yml', 'yaml'], ['.xml', 'xml'],
  ['.toml', 'toml'], ['.ini', 'ini'], ['.env', 'env'], ['.properties', 'properties'], ['.ndjson', 'ndjson'],
  ['.jsonl', 'jsonl'], ['.docx', 'docx'], ['.xlsx', 'xlsx'], ['.pptx', 'pptx'], ['.pdf', 'pdf'],
  ['.epub', 'epub'], ['.rtf', 'rtf'], ['.odt', 'odt'], ['.ods', 'ods'], ['.odp', 'odp'], ['.odg', 'odg'],
  ['.fodt', 'fodt'], ['.fods', 'fods'], ['.fodp', 'fodp'], ['.fodg', 'fodg'], ['.tex', 'latex'],
  ['.latex', 'latex'], ['.rst', 'rst'], ['.org', 'org'], ['.adoc', 'asciidoc'], ['.asciidoc', 'asciidoc'],
  ['.svg', 'svg'], ['.dxf', 'dxf'], ['.mmd', 'mermaid'], ['.mermaid', 'mermaid'], ['.ics', 'ics'],
  ['.vcf', 'vcf'], ['.srt', 'srt'], ['.vtt', 'vtt'], ['.ttml', 'ttml'], ['.ass', 'ass'], ['.eml', 'eml'],
  ['.ipynb', 'ipynb'], ['.mhtml', 'mhtml'], ['.mht', 'mhtml'], ['.rss', 'rss'], ['.atom', 'atom'],
  ['.man', 'man'], ['.roff', 'roff'], ['.docjson', 'docjson'], ['.plist', 'plist'], ['.commonmark', 'commonmark'],
  ['.gfm', 'gfm'], ['.mdx', 'mdx'],
])

export const DOC_FORMAT_ALIASES = new Map([
  ['md', 'markdown'], ['htm', 'html'], ['yml', 'yaml'], ['tex', 'latex'], ['adoc', 'asciidoc'],
  ['mht', 'mhtml'], ['text', 'txt'], ['mmd', 'mermaid'],
])

export const IMAGE_FORMATS = new Map([
  ['png', { format: 'png', ext: '.png', mime: 'image/png', magic: [0x89, 0x50, 0x4e, 0x47] }],
  ['jpeg', { format: 'jpeg', ext: '.jpg', mime: 'image/jpeg', magic: [0xff, 0xd8, 0xff] }],
  ['gif', { format: 'gif', ext: '.gif', mime: 'image/gif', magic: [0x47, 0x49, 0x46, 0x38] }],
  ['bmp', { format: 'bmp', ext: '.bmp', mime: 'image/bmp', magic: [0x42, 0x4d] }],
  ['tiff', { format: 'tiff', ext: '.tiff', mime: 'image/tiff', magic: [0x49, 0x49, 0x2a, 0x00] }],
  ['pnm', { format: 'pnm', ext: '.pnm', mime: 'image/x-portable-anymap', magic: [0x50, 0x36, 0x0a] }],
])

export const IMAGE_ALIASES = new Map([
  ['jpg', 'jpeg'], ['jpe', 'jpeg'], ['tif', 'tiff'], ['ppm', 'pnm'], ['pgm', 'pnm'], ['pbm', 'pnm'],
])

export function normalizeSourceFormat(file, override) {
  if (typeof override === 'string' && override.trim().length > 0) {
    const key = override.trim().toLowerCase()
    return DOC_FORMAT_ALIASES.get(key) ?? key
  }
  return DOC_FORMAT_BY_EXT.get(path.extname(file).toLowerCase()) ?? ''
}

export function normalizeImageFormat(value) {
  const raw = typeof value === 'string' && value.trim().length > 0 ? value.trim().toLowerCase() : 'png'
  const key = IMAGE_ALIASES.get(raw) ?? raw
  const entry = IMAGE_FORMATS.get(key)
  if (!entry) throw new Error(`unsupported image format "${value}"; use png, jpeg, gif, bmp, tiff or pnm`)
  return entry
}

export function matchesImageMagic(buffer, format) {
  const entry = IMAGE_FORMATS.get(format)
  if (!entry) return false
  return entry.magic.every((byte, index) => buffer[index] === byte)
}

function tiffNumber(buffer, offset, little, type) {
  if (type === 3) return little ? buffer.readUInt16LE(offset) : buffer.readUInt16BE(offset)
  if (type === 4) return little ? buffer.readUInt32LE(offset) : buffer.readUInt32BE(offset)
  return 0
}

export function imageDimensions(buffer, format) {
  const width = 0
  const height = 0
  if (!Buffer.isBuffer(buffer)) return { width, height }
  try {
    if (format === 'png' && buffer.length >= 24) return { width: buffer.readUInt32BE(16), height: buffer.readUInt32BE(20) }
    if (format === 'gif' && buffer.length >= 10) return { width: buffer.readUInt16LE(6), height: buffer.readUInt16LE(8) }
    if (format === 'bmp' && buffer.length >= 26) return { width: Math.abs(buffer.readInt32LE(18)), height: Math.abs(buffer.readInt32LE(22)) }
    if (format === 'jpeg') {
      let at = 2
      while (at + 4 <= buffer.length) {
        if (buffer[at] !== 0xff) { at += 1; continue }
        let marker = buffer[at + 1]
        while (marker === 0xff && at + 2 < buffer.length) { at += 1; marker = buffer[at + 1] }
        if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) { at += 2; continue }
        if (marker === 0xd9 || marker === 0xda) break
        if (at + 4 > buffer.length) break
        const length = buffer.readUInt16BE(at + 2)
        if (marker >= 0xc0 && marker <= 0xcf && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc) {
          if (at + 9 > buffer.length) break
          return { width: buffer.readUInt16BE(at + 7), height: buffer.readUInt16BE(at + 5) }
        }
        if (length < 2) break
        at += 2 + length
      }
      return { width, height }
    }
    if (format === 'tiff' && buffer.length >= 8) {
      const little = buffer.toString('latin1', 0, 2) === 'II'
      const ifd = (little ? buffer.readUInt32LE(4) : buffer.readUInt32BE(4))
      if (ifd + 2 <= buffer.length) {
        const count = little ? buffer.readUInt16LE(ifd) : buffer.readUInt16BE(ifd)
        let w = 0
        let h = 0
        for (let index = 0; index < count; index += 1) {
          const entry = ifd + 2 + index * 12
          if (entry + 12 > buffer.length) break
          const tag = little ? buffer.readUInt16LE(entry) : buffer.readUInt16BE(entry)
          const type = little ? buffer.readUInt16LE(entry + 2) : buffer.readUInt16BE(entry + 2)
          const value = tiffNumber(buffer, entry + 8, little, type)
          if (tag === 256) w = value
          if (tag === 257) h = value
        }
        return { width: w, height: h }
      }
    }
    if (format === 'pnm' && buffer.length >= 7) {
      const text = buffer.toString('latin1', 0, Math.min(buffer.length, 4096))
      const tokens = text.replace(/#[^\n\r]*/gu, ' ').trim().split(/\s+/u)
      if (tokens.length >= 3 && /^P[1-6]$/u.test(tokens[0])) return { width: Number(tokens[1]) || 0, height: Number(tokens[2]) || 0 }
    }
  } catch { /* malformed output handled by caller magic checks */ }
  return { width, height }
}
