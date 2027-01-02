import zlib from 'node:zlib'

const CRC_TABLE = new Uint32Array(256)
for (let n = 0; n < 256; n += 1) {
  let c = n
  for (let k = 0; k < 8; k += 1) c = (c & 1) !== 0 ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1)
  CRC_TABLE[n] = c >>> 0
}

export function crc32(buffer) {
  let crc = 0xffffffff
  for (let i = 0; i < buffer.length; i += 1) crc = CRC_TABLE[(crc ^ buffer[i]) & 0xff] ^ (crc >>> 8)
  return (crc ^ 0xffffffff) >>> 0
}

function safeName(name) {
  const value = String(name)
  if (value.length === 0 || value.length > 240) throw new Error('archive entry name must be 1..240 characters')
  if (value.startsWith('/') || value.startsWith('\\') || /^[A-Za-z]:/u.test(value)) throw new Error(`absolute archive entry name rejected: ${value}`)
  if (value.includes('\\') || value.split('/').some((part) => part === '..' || part === '' || part === '.')) throw new Error(`unsafe archive entry name rejected: ${value}`)
  return value
}

function dosDateTime(value) {
  const date = value instanceof Date && !Number.isNaN(value.getTime()) ? value : new Date()
  const year = Math.min(2107, Math.max(1980, date.getFullYear()))
  const day = ((year - 1980) << 9) | ((date.getMonth() + 1) << 5) | date.getDate()
  const time = (date.getHours() << 11) | (date.getMinutes() << 5) | Math.floor(date.getSeconds() / 2)
  return { day: day & 0xffff, time: time & 0xffff }
}

export function createZip(files) {
  if (!Array.isArray(files)) throw new Error('createZip expects an array of files')
  const sorted = [...files].sort((a, b) => {
    const left = safeName(a.name)
    const right = safeName(b.name)
    return left < right ? -1 : left > right ? 1 : 0
  })
  const chunks = []
  const central = []
  let offset = 0

  for (const file of sorted) {
    const name = safeName(file.name)
    const nameBytes = Buffer.from(name, 'utf8')
    const data = Buffer.isBuffer(file.data) ? file.data : Buffer.from(file.data ?? '')
    if (data.length > 0xffffffff) throw new Error(`file is too large for ZIP32: ${name}`)
    const deflated = data.length > 0 ? zlib.deflateRawSync(data, { level: 6 }) : Buffer.alloc(0)
    const useDeflate = deflated.length > 0 && deflated.length < data.length
    const method = useDeflate && data.length > 0 ? 8 : 0
    const body = method === 8 ? deflated : data
    const crc = crc32(data)
    const { day, time } = dosDateTime(file.mtime)
    const local = Buffer.alloc(30)
    local.writeUInt32LE(0x04034b50, 0)
    local.writeUInt16LE(20, 4)
    local.writeUInt16LE(0x0800, 6)
    local.writeUInt16LE(method, 8)
    local.writeUInt16LE(time, 10)
    local.writeUInt16LE(day, 12)
    local.writeUInt32LE(crc, 14)
    local.writeUInt32LE(body.length, 18)
    local.writeUInt32LE(data.length, 22)
    local.writeUInt16LE(nameBytes.length, 26)
    local.writeUInt16LE(0, 28)
    const headerOffset = offset
    chunks.push(local, nameBytes, body)
    offset += local.length + nameBytes.length + body.length

    const dir = Buffer.alloc(46)
    dir.writeUInt32LE(0x02014b50, 0)
    dir.writeUInt16LE(20, 4)
    dir.writeUInt16LE(20, 6)
    dir.writeUInt16LE(0x0800, 8)
    dir.writeUInt16LE(method, 10)
    dir.writeUInt16LE(time, 12)
    dir.writeUInt16LE(day, 14)
    dir.writeUInt32LE(crc, 16)
    dir.writeUInt32LE(body.length, 20)
    dir.writeUInt32LE(data.length, 24)
    dir.writeUInt16LE(nameBytes.length, 28)
    dir.writeUInt16LE(0, 30)
    dir.writeUInt16LE(0, 32)
    dir.writeUInt16LE(0, 34)
    dir.writeUInt16LE(0, 36)
    dir.writeUInt32LE(0, 38)
    dir.writeUInt32LE(headerOffset, 42)
    central.push(dir, nameBytes)
  }

  const centralOffset = offset
  let centralSize = 0
  for (const part of central) {
    chunks.push(part)
    centralSize += part.length
  }
  const end = Buffer.alloc(22)
  end.writeUInt32LE(0x06054b50, 0)
  end.writeUInt16LE(0, 4)
  end.writeUInt16LE(0, 6)
  end.writeUInt16LE(sorted.length, 8)
  end.writeUInt16LE(sorted.length, 10)
  end.writeUInt32LE(centralSize, 12)
  end.writeUInt32LE(centralOffset, 16)
  end.writeUInt16LE(0, 20)
  chunks.push(end)
  return Buffer.concat(chunks)
}

export function parseZip(buffer, options = {}) {
  if (!Buffer.isBuffer(buffer)) throw new Error('parseZip expects a Buffer')
  const limit = Math.max(1, Math.min(5000, Number.isFinite(options.limit) ? Math.trunc(options.limit) : 500))
  let eocd = -1
  for (let i = buffer.length - 22; i >= Math.max(0, buffer.length - 22 - 0xffff); i -= 1) {
    if (buffer.readUInt32LE(i) === 0x06054b50) { eocd = i; break }
  }
  if (eocd < 0) throw new Error('ZIP end-of-central-directory record not found')
  const totalEntries = buffer.readUInt16LE(eocd + 10)
  const cdSize = buffer.readUInt32LE(eocd + 12)
  const cdOffset = buffer.readUInt32LE(eocd + 16)
  if (cdOffset + cdSize > buffer.length) throw new Error('ZIP central directory is outside the file')
  const entries = []
  let cursor = cdOffset
  let totalUncompressed = 0
  let totalCompressed = 0
  for (let index = 0; index < totalEntries; index += 1) {
    if (cursor + 46 > buffer.length || buffer.readUInt32LE(cursor) !== 0x02014b50) throw new Error(`invalid ZIP central directory record at ${cursor}`)
    const flags = buffer.readUInt16LE(cursor + 8)
    const method = buffer.readUInt16LE(cursor + 10)
    const crc = buffer.readUInt32LE(cursor + 16)
    const compressedSize = buffer.readUInt32LE(cursor + 20)
    const size = buffer.readUInt32LE(cursor + 24)
    const nameLength = buffer.readUInt16LE(cursor + 28)
    const extraLength = buffer.readUInt16LE(cursor + 30)
    const commentLength = buffer.readUInt16LE(cursor + 32)
    const localOffset = buffer.readUInt32LE(cursor + 42)
    const end = cursor + 46 + nameLength + extraLength + commentLength
    if (end > buffer.length) throw new Error('ZIP central directory entry is truncated')
    const name = buffer.subarray(cursor + 46, cursor + 46 + nameLength).toString((flags & 0x0800) !== 0 ? 'utf8' : 'latin1')
    totalUncompressed += size
    totalCompressed += compressedSize
    if (entries.length < limit) entries.push({ name, size, compressed_size: compressedSize, method, crc32: crc.toString(16).padStart(8, '0'), offset: localOffset })
    cursor = end
  }
  return { entries, total_entries: totalEntries, total_uncompressed: totalUncompressed, total_compressed: totalCompressed, truncated: totalEntries > entries.length }
}
