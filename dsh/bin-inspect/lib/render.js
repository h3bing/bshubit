/**
 * Small zero-dependency PNG renderer for binary visualisations.
 * Draws rectangles and a compact 5x7 bitmap font; no native canvas.
 */
import zlib from 'node:zlib'

const CRC_TABLE = (() => {
  const table = new Uint32Array(256)
  for (let index = 0; index < 256; index += 1) {
    let value = index
    for (let bit = 0; bit < 8; bit += 1) value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1
    table[index] = value >>> 0
  }
  return table
})()

function crc32(buffer) {
  let value = 0xffffffff
  for (const byte of buffer) value = CRC_TABLE[(value ^ byte) & 0xff] ^ (value >>> 8)
  return (value ^ 0xffffffff) >>> 0
}

function chunk(type, data) {
  const name = Buffer.from(type, 'ascii')
  const body = Buffer.concat([name, data])
  const length = Buffer.alloc(4)
  length.writeUInt32BE(data.length, 0)
  const checksum = Buffer.alloc(4)
  checksum.writeUInt32BE(crc32(body), 0)
  return Buffer.concat([length, body, checksum])
}

export function encodePng(width, height, rgba) {
  const raw = Buffer.alloc((width * 4 + 1) * height)
  for (let y = 0; y < height; y += 1) {
    raw[y * (width * 4 + 1)] = 0
    rgba.copy(raw, y * (width * 4 + 1) + 1, y * width * 4, (y + 1) * width * 4)
  }
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width, 0)
  header.writeUInt32BE(height, 4)
  header[8] = 8
  header[9] = 6
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', header),
    chunk('IDAT', zlib.deflateSync(raw, { level: 9 })),
    chunk('IEND', Buffer.alloc(0)),
  ])
}

const FONT = {
  ' ': ['00000', '00000', '00000', '00000', '00000', '00000', '00000'],
  '.': ['00000', '00000', '00000', '00000', '00000', '01100', '01100'],
  ':': ['00000', '01100', '01100', '00000', '01100', '01100', '00000'],
  '/': ['00001', '00010', '00010', '00100', '01000', '01000', '10000'],
  '-': ['00000', '00000', '00000', '11111', '00000', '00000', '00000'],
  '_': ['00000', '00000', '00000', '00000', '00000', '00000', '11111'],
  '%': ['11001', '11011', '00010', '00100', '01000', '11011', '10011'],
  '#': ['01010', '01010', '11111', '01010', '11111', '01010', '01010'],
  '?': ['01110', '10001', '00001', '00010', '00100', '00000', '00100'],
  '(': ['00010', '00100', '01000', '01000', '01000', '00100', '00010'],
  ')': ['01000', '00100', '00010', '00010', '00010', '00100', '01000'],
  A: ['01110', '10001', '10001', '11111', '10001', '10001', '10001'],
  B: ['11110', '10001', '10001', '11110', '10001', '10001', '11110'],
  C: ['01110', '10001', '10000', '10000', '10000', '10001', '01110'],
  D: ['11110', '10001', '10001', '10001', '10001', '10001', '11110'],
  E: ['11111', '10000', '10000', '11110', '10000', '10000', '11111'],
  F: ['11111', '10000', '10000', '11110', '10000', '10000', '10000'],
  G: ['01110', '10001', '10000', '10111', '10001', '10001', '01111'],
  H: ['10001', '10001', '10001', '11111', '10001', '10001', '10001'],
  I: ['01110', '00100', '00100', '00100', '00100', '00100', '01110'],
  J: ['00111', '00010', '00010', '00010', '10010', '10010', '01100'],
  K: ['10001', '10010', '10100', '11000', '10100', '10010', '10001'],
  L: ['10000', '10000', '10000', '10000', '10000', '10000', '11111'],
  M: ['10001', '11011', '10101', '10101', '10001', '10001', '10001'],
  N: ['10001', '11001', '10101', '10011', '10001', '10001', '10001'],
  O: ['01110', '10001', '10001', '10001', '10001', '10001', '01110'],
  P: ['11110', '10001', '10001', '11110', '10000', '10000', '10000'],
  Q: ['01110', '10001', '10001', '10001', '10101', '10010', '01101'],
  R: ['11110', '10001', '10001', '11110', '10100', '10010', '10001'],
  S: ['01111', '10000', '10000', '01110', '00001', '00001', '11110'],
  T: ['11111', '00100', '00100', '00100', '00100', '00100', '00100'],
  U: ['10001', '10001', '10001', '10001', '10001', '10001', '01110'],
  V: ['10001', '10001', '10001', '10001', '10001', '01010', '00100'],
  W: ['10001', '10001', '10001', '10101', '10101', '10101', '01010'],
  X: ['10001', '10001', '01010', '00100', '01010', '10001', '10001'],
  Y: ['10001', '10001', '01010', '00100', '00100', '00100', '00100'],
  Z: ['11111', '00001', '00010', '00100', '01000', '10000', '11111'],
  '0': ['01110', '10001', '10011', '10101', '11001', '10001', '01110'],
  '1': ['00100', '01100', '00100', '00100', '00100', '00100', '01110'],
  '2': ['01110', '10001', '00001', '00010', '00100', '01000', '11111'],
  '3': ['11110', '00001', '00001', '01110', '00001', '00001', '11110'],
  '4': ['00010', '00110', '01010', '10010', '11111', '00010', '00010'],
  '5': ['11111', '10000', '11110', '00001', '00001', '10001', '01110'],
  '6': ['00110', '01000', '10000', '11110', '10001', '10001', '01110'],
  '7': ['11111', '00001', '00010', '00100', '01000', '01000', '01000'],
  '8': ['01110', '10001', '10001', '01110', '10001', '10001', '01110'],
  '9': ['01110', '10001', '10001', '01111', '00001', '00010', '01100'],
}

class Canvas {
  constructor(width, height, background = [16, 19, 26, 255]) {
    this.width = width
    this.height = height
    this.pixels = Buffer.alloc(width * height * 4)
    this.fill(0, 0, width, height, background)
  }

  fill(x, y, width, height, color) {
    for (let row = Math.max(0, y); row < Math.min(this.height, y + height); row += 1) {
      for (let column = Math.max(0, x); column < Math.min(this.width, x + width); column += 1) {
        const at = (row * this.width + column) * 4
        this.pixels[at] = color[0]
        this.pixels[at + 1] = color[1]
        this.pixels[at + 2] = color[2]
        this.pixels[at + 3] = color[3] ?? 255
      }
    }
  }

  text(x, y, value, color = [230, 237, 247, 255], scale = 2) {
    let cursor = x
    for (const character of String(value).toUpperCase()) {
      const glyph = FONT[character] ?? FONT['?']
      for (let row = 0; row < glyph.length; row += 1) {
        for (let column = 0; column < glyph[row].length; column += 1) {
          if (glyph[row][column] === '1') this.fill(cursor + column * scale, y + row * scale, scale, scale, color)
        }
      }
      cursor += 6 * scale
    }
  }

  png() {
    return encodePng(this.width, this.height, this.pixels)
  }
}

function colorForSection(section) {
  const flags = Number(section.flags ?? 0)
  const executable = (flags & 0x20000000) !== 0 || (flags & 0x4) !== 0
  const writable = (flags & 0x80000000) !== 0 || (flags & 0x1) !== 0
  if (executable && writable) return [220, 70, 70, 255]
  if (executable) return [88, 166, 255, 255]
  if (writable) return [80, 200, 120, 255]
  return [150, 150, 160, 255]
}

export function renderSections(parsed, options = {}) {
  const width = options.width ?? 960
  const height = options.height ?? 420
  const canvas = new Canvas(width, height)
  const sections = (parsed.sections ?? []).slice(0, 12)
  const maxSize = Math.max(1, ...sections.map((section) => Math.max(section.size ?? section.virtual_size ?? 0, 1)))
  canvas.text(16, 12, `${parsed.format}${parsed.bits ?? ''} ${parsed.kind ?? ''} ${parsed.machine_name ?? ''}`, [240, 240, 245, 255], 2)
  canvas.text(16, 36, `SECTIONS ${sections.length}  FILE ${parsed.source_size ?? ''} BYTES`, [150, 160, 175, 255], 2)
  const rowHeight = Math.min(26, Math.floor((height - 70) / Math.max(1, sections.length)))
  sections.forEach((section, index) => {
    const y = 62 + index * rowHeight
    const size = section.size ?? section.virtual_size ?? 0
    const barWidth = Math.max(2, Math.round((width - 420) * (size / maxSize)))
    canvas.text(16, y, String(section.name).slice(0, 18), [220, 225, 235, 255], 2)
    canvas.fill(250, y + 4, barWidth, Math.max(4, rowHeight - 8), colorForSection(section))
    canvas.text(260 + barWidth, y, `${size}  ENT ${section.entropy ?? 0}`, [170, 180, 195, 255], 1)
  })
  canvas.text(16, height - 22, 'BLUE=CODE  GREEN=DATA  GREY=RODATA  RED=WX', [130, 140, 155, 255], 1)
  return canvas.png()
}

function entropyOf(buffer, start, length) {
  if (length <= 0) return 0
  const counts = new Array(256).fill(0)
  for (let index = 0; index < length; index += 1) counts[buffer[start + index]] += 1
  let value = 0
  for (const count of counts) {
    if (count === 0) continue
    const p = count / length
    value -= p * Math.log2(p)
  }
  return value
}

export function renderEntropy(buffer, parsed, options = {}) {
  const width = options.width ?? 960
  const height = options.height ?? 300
  const canvas = new Canvas(width, height)
  const columns = 64
  const rows = 12
  const block = Math.max(1, Math.floor(buffer.length / (columns * rows)))
  let total = 0
  let minimum = 8
  let maximum = 0
  for (let row = 0; row < rows; row += 1) {
    for (let column = 0; column < columns; column += 1) {
      const offset = (row * columns + column) * block
      const value = offset < buffer.length ? entropyOf(buffer, offset, Math.min(block, buffer.length - offset)) : 0
      total += value
      minimum = Math.min(minimum, value)
      maximum = Math.max(maximum, value)
      const ratio = Math.max(0, Math.min(1, value / 8))
      const color = [Math.round(40 + ratio * 200), Math.round(190 - ratio * 120), Math.round(60 + ratio * 20), 255]
      canvas.fill(16 + column * 14, 70 + row * 16, 12, 14, color)
    }
  }
  canvas.text(16, 12, `ENTROPY MAP ${buffer.length} BYTES`, [240, 240, 245, 255], 2)
  canvas.text(16, 38, `MIN ${minimum.toFixed(2)}  MEAN ${(total / (columns * rows)).toFixed(2)}  MAX ${maximum.toFixed(2)}`, [150, 160, 175, 255], 2)
  canvas.text(16, height - 20, 'GREEN=LOW  YELLOW=MEDIUM  RED=HIGH', [130, 140, 155, 255], 1)
  return canvas.png()
}

function decodeDib(payload, icon = false) {
  const headerSize = payload.length >= 4 ? payload.readUInt32LE(0) : 0
  if (headerSize < 40 || headerSize > payload.length) return null
  const width = payload.readInt32LE(4)
  let height = payload.readInt32LE(8)
  const topDown = height < 0
  height = Math.abs(height)
  const bitCount = payload.readUInt16LE(14)
  const compression = payload.readUInt32LE(16)
  if (width <= 0 || height <= 0 || compression !== 0) return null
  if (icon && height > 0 && height % 2 === 0) height /= 2
  const paletteCount = payload.length >= 40 ? payload.readUInt32LE(32) : 0
  const paletteSize = bitCount <= 8 ? Math.max(1, paletteCount) * 4 : 0
  const offset = headerSize + paletteSize
  const rowSize = Math.floor((bitCount * width + 31) / 32) * 4
  if (offset + rowSize * height > payload.length) return null
  const pixels = Buffer.alloc(width * height * 4)
  let alphaSeen = false
  for (let row = 0; row < height; row += 1) {
    const sourceRow = topDown ? row : height - 1 - row
    const source = offset + sourceRow * rowSize
    for (let column = 0; column < width; column += 1) {
      const target = (row * width + column) * 4
      if (bitCount === 32) {
        const at = source + column * 4
        pixels[target] = payload[at + 2]
        pixels[target + 1] = payload[at + 1]
        pixels[target + 2] = payload[at]
        pixels[target + 3] = payload[at + 3] || 0
        if (pixels[target + 3] !== 0) alphaSeen = true
      } else if (bitCount === 24) {
        const at = source + column * 3
        pixels[target] = payload[at + 2]
        pixels[target + 1] = payload[at + 1]
        pixels[target + 2] = payload[at]
        pixels[target + 3] = 255
      } else if (bitCount === 8) {
        const index = payload[source + column]
        const at = headerSize + index * 4
        pixels[target] = payload[at + 2]
        pixels[target + 1] = payload[at + 1]
        pixels[target + 2] = payload[at]
        pixels[target + 3] = 255
      } else {
        return null
      }
    }
  }
  if (bitCount === 32 && !alphaSeen) for (let index = 3; index < pixels.length; index += 4) pixels[index] = 255
  return { width, height, pixels }
}

export function decodeImageResource(payload, kind = 'icon') {
  if (payload.length >= 24 && payload[0] === 0x89 && payload[1] === 0x50 && payload[2] === 0x4e && payload[3] === 0x47) {
    return { width: payload.readUInt32BE(16), height: payload.readUInt32BE(20), png: payload }
  }
  if (kind === 'icon') {
    if (payload.length > 6 && payload.readUInt16LE(0) === 0 && payload.readUInt16LE(2) === 1) {
      const first = 6
      const size = payload.readUInt32LE(first + 8)
      const offset = payload.readUInt32LE(first + 12)
      const image = payload.subarray(offset, offset + size)
      return image.length > 40 ? decodeDib(image, true) : null
    }
    return decodeDib(payload, true)
  }
  return decodeDib(payload, false)
}

export function renderImageResource(payload, kind, options = {}) {
  const decoded = decodeImageResource(payload, kind)
  if (!decoded) return null
  if (decoded.png) return decoded.png
  const size = options.size ?? 256
  const canvas = new Canvas(size, size, [24, 26, 32, 255])
  for (let row = 0; row < size; row += 8) {
    for (let column = 0; column < size; column += 8) {
      if (((row / 8) + (column / 8)) % 2 === 0) canvas.fill(column, row, 8, 8, [38, 42, 50, 255])
    }
  }
  const scale = Math.min(size / decoded.width, size / decoded.height)
  const targetWidth = Math.max(1, Math.floor(decoded.width * scale))
  const targetHeight = Math.max(1, Math.floor(decoded.height * scale))
  const originX = Math.floor((size - targetWidth) / 2)
  const originY = Math.floor((size - targetHeight) / 2)
  for (let row = 0; row < targetHeight; row += 1) {
    for (let column = 0; column < targetWidth; column += 1) {
      const sourceX = Math.min(decoded.width - 1, Math.floor(column / scale))
      const sourceY = Math.min(decoded.height - 1, Math.floor(row / scale))
      const at = (sourceY * decoded.width + sourceX) * 4
      canvas.fill(originX + column, originY + row, 1, 1, [decoded.pixels[at], decoded.pixels[at + 1], decoded.pixels[at + 2], decoded.pixels[at + 3]])
    }
  }
  canvas.text(8, size - 16, `${decoded.width}X${decoded.height}`, [220, 225, 235, 255], 1)
  return canvas.png()
}
