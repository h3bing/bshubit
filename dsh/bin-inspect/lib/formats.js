/**
 * Zero-dependency executable parsers for PE, ELF and Mach-O, plus strings,
 * hex dumps and a bounded directory scan. Pure functions over a Node Buffer;
 * no file names, no execution, no network.
 */

const TEXT_CHARS = 0x20

export function u16le(b, o) { return o + 2 <= b.length ? b.readUInt16LE(o) : 0 }
export function u16be(b, o) { return o + 2 <= b.length ? b.readUInt16BE(o) : 0 }
export function u32le(b, o) { return o + 4 <= b.length ? b.readUInt32LE(o) : 0 }
export function u32be(b, o) { return o + 4 <= b.length ? b.readUInt32BE(o) : 0 }
export function i32le(b, o) { return o + 4 <= b.length ? b.readInt32LE(o) : 0 }
export function u64le(b, o) { return o + 8 <= b.length ? b.readBigUInt64LE(o) : 0n }
export function u64be(b, o) { return o + 8 <= b.length ? b.readBigUInt64BE(o) : 0n }

export function cstr(b, offset, max = 512) {
  if (offset < 0 || offset >= b.length) return ''
  const end = Math.min(b.length, offset + max)
  let i = offset
  while (i < end && b[i] !== 0) i += 1
  return b.toString('utf8', offset, i)
}

function ascii(b, offset, length) {
  if (offset < 0 || offset >= b.length) return ''
  return b.toString('ascii', offset, Math.min(b.length, offset + length)).replace(/\0+$/u, '')
}

export function entropy(b, offset, length) {
  if (length <= 0 || offset < 0 || offset + length > b.length) return 0
  const counts = new Array(256).fill(0)
  for (let i = 0; i < length; i += 1) counts[b[offset + i]] += 1
  let value = 0
  for (const count of counts) {
    if (count === 0) continue
    const p = count / length
    value -= p * Math.log2(p)
  }
  return Math.round(value * 1000) / 1000
}

function align4(value) { return (value + 3) & ~3 }

export function detect(b) {
  if (b.length >= 2 && b[0] === 0x4d && b[1] === 0x5a) return { format: 'PE', family: 'pe' }
  if (b.length >= 4 && b[0] === 0x7f && b[1] === 0x45 && b[2] === 0x4c && b[3] === 0x46) return { format: 'ELF', family: 'elf' }
  if (b.length >= 8 && b.toString('ascii', 0, 8) === '!<arch>\n') return { format: 'Archive', family: 'archive' }
  if (b.length >= 4) {
    const magic = b.readUInt32BE(0)
    if (magic === 0xfeedface || magic === 0xfeedfacf || magic === 0xcefaedfe || magic === 0xcffaedfe) return { format: 'Mach-O', family: 'macho' }
    if (magic === 0xcafebabe || magic === 0xbebafeca) return { format: 'Mach-O fat', family: 'macho-fat' }
  }
  if (b.length >= 20) {
    const machine = u16le(b, 0)
    const sections = u16le(b, 2)
    if ([0x014c, 0x8664, 0x01c0, 0x01c4, 0xaa64, 0x0200].includes(machine) && sections > 0 && sections <= 96) return { format: 'COFF', family: 'coff' }
  }
  return null
}

export const PE_MACHINE = {
  0x014c: 'x86', 0x8664: 'x64', 0x01c0: 'ARM', 0x01c4: 'ARMv7', 0xaa64: 'ARM64', 0x0200: 'IA64',
}
export const PE_SUBSYSTEM = {
  1: 'native', 2: 'gui', 3: 'console', 7: 'posix', 9: 'windows-ce', 10: 'efi-application', 11: 'efi-boot-service', 12: 'efi-runtime', 13: 'efi-rom', 14: 'xbox', 16: 'windows-phone',
}
export const ELF_MACHINE = {
  0: 'none', 2: 'SPARC', 3: 'x86', 8: 'MIPS', 20: 'PowerPC', 21: 'PowerPC64', 22: 'S390', 40: 'ARM', 42: 'SuperH', 50: 'IA64', 62: 'x86-64', 183: 'AArch64', 243: 'RISC-V', 258: 'LoongArch',
}
export const MACHO_CPU = {
  7: 'x86', 0x01000007: 'x86-64', 12: 'ARM', 0x0100000c: 'ARM64', 18: 'PowerPC',
}

function peKind(characteristics) {
  if (characteristics & 0x2000) return 'dll'
  if (characteristics & 0x0002) return 'executable'
  return 'unknown'
}

function parsePe(b) {
  const peOffset = u32le(b, 0x3c)
  if (b.toString('ascii', peOffset, peOffset + 4) !== 'PE\0\0') throw new Error('PE signature not found')
  const coff = peOffset + 4
  const machine = u16le(b, coff)
  const sectionCount = u16le(b, coff + 2)
  const timestamp = u32le(b, coff + 4)
  const symbolTable = u32le(b, coff + 8)
  const symbolCount = u16le(b, coff + 12)
  const optionalSize = u16le(b, coff + 16)
  const characteristics = u16le(b, coff + 18)
  const opt = coff + 20
  const magic = u16le(b, opt)
  const bits = magic === 0x20b ? 64 : 32
  const pe32plus = bits === 64
  const entry = u32le(b, opt + 16)
  const imageBase = pe32plus ? Number(u64le(b, opt + 24)) : u32le(b, opt + 28)
  const sectionAlignment = u32le(b, opt + 32)
  const fileAlignment = u32le(b, opt + 36)
  const imageSize = u32le(b, opt + 56)
  const headerSize = u32le(b, opt + 60)
  const subsystem = u16le(b, opt + 68)
  const dllCharacteristics = u16le(b, opt + 70)
  const directoryOffset = opt + (pe32plus ? 112 : 96)
  const directoryCount = u32le(b, opt + (pe32plus ? 108 : 92))
  const directories = []
  for (let i = 0; i < Math.min(directoryCount, 16); i += 1) {
    directories.push({ rva: u32le(b, directoryOffset + i * 8), size: u32le(b, directoryOffset + i * 8 + 4) })
  }

  const sectionTable = opt + optionalSize
  const sections = []
  for (let i = 0; i < sectionCount; i += 1) {
    const at = sectionTable + i * 40
    if (at + 40 > b.length) break
    const name = ascii(b, at, 8)
    const virtualSize = u32le(b, at + 8)
    const virtualAddress = u32le(b, at + 12)
    const rawSize = u32le(b, at + 16)
    const rawPointer = u32le(b, at + 20)
    const relocPointer = u32le(b, at + 24)
    const linePointer = u32le(b, at + 28)
    const relocCount = u16le(b, at + 32)
    const lineCount = u16le(b, at + 34)
    const flags = u32le(b, at + 36)
    sections.push({
      index: i, name,
      virtual_size: virtualSize,
      virtual_address: virtualAddress,
      raw_size: rawSize,
      raw_pointer: rawPointer,
      relocations: relocCount,
      flags,
      flags_text: peSectionFlags(flags),
      entropy: rawSize > 0 ? entropy(b, rawPointer, Math.min(rawSize, b.length - rawPointer)) : 0,
      relocation_pointer: relocPointer,
      line_pointer: linePointer,
      line_count: lineCount,
    })
  }

  const rvaToOffset = (rva) => {
    if (rva < headerSize) return rva
    for (const section of sections) {
      const span = Math.max(section.virtual_size, section.raw_size)
      if (rva >= section.virtual_address && rva < section.virtual_address + span) {
        return section.raw_pointer + (rva - section.virtual_address)
      }
    }
    return -1
  }

  const imports = []
  const importDir = directories[1] ?? { rva: 0, size: 0 }
  if (importDir.rva > 0) {
    const table = rvaToOffset(importDir.rva)
    if (table >= 0) {
      for (let index = 0; index < 4096; index += 1) {
        const base = table + index * 20
        if (base + 20 > b.length) break
        const originalFirstThunk = u32le(b, base)
        const nameRva = u32le(b, base + 12)
        const firstThunk = u32le(b, base + 16)
        if (originalFirstThunk === 0 && nameRva === 0 && firstThunk === 0) break
        const module = cstr(b, rvaToOffset(nameRva), 256)
        const thunkRva = originalFirstThunk || firstThunk
        const thunkOffset = rvaToOffset(thunkRva)
        if (thunkOffset < 0) continue
        for (let slot = 0; slot < 8192; slot += 1) {
          const at = thunkOffset + slot * (bits === 64 ? 8 : 4)
          if (at + (bits === 64 ? 8 : 4) > b.length) break
          const value = bits === 64 ? u64le(b, at) : BigInt(u32le(b, at))
          if (value === 0n) break
          const ordinalFlag = bits === 64 ? (value & 0x8000000000000000n) !== 0n : (value & 0x80000000n) !== 0n
          if (ordinalFlag) {
            imports.push({ module, name: '', ordinal: Number(value & 0xffffn), by_ordinal: true, iat: Number(BigInt(firstThunk) + BigInt(slot * (bits === 64 ? 8 : 4))) })
          } else {
            const nameOffset = rvaToOffset(Number(value & 0x7fffffffn))
            imports.push({ module, name: nameOffset >= 0 ? cstr(b, nameOffset + 2, 256) : '', ordinal: 0, by_ordinal: false, iat: Number(BigInt(firstThunk) + BigInt(slot * (bits === 64 ? 8 : 4))) })
          }
        }
      }
    }
  }

  const exports = []
  const exportDir = directories[0] ?? { rva: 0, size: 0 }
  let exportName = ''
  if (exportDir.rva > 0) {
    const table = rvaToOffset(exportDir.rva)
    if (table >= 0 && table + 40 <= b.length) {
      exportName = cstr(b, rvaToOffset(u32le(b, table + 12)), 256)
      const base = u32le(b, table + 16)
      const functionCount = u32le(b, table + 20)
      const nameCount = u32le(b, table + 24)
      const functions = rvaToOffset(u32le(b, table + 28))
      const names = rvaToOffset(u32le(b, table + 32))
      const ordinals = rvaToOffset(u32le(b, table + 36))
      const named = new Map()
      if (names >= 0 && ordinals >= 0) {
        for (let i = 0; i < Math.min(nameCount, 65535); i += 1) {
          const nameRva = u32le(b, names + i * 4)
          const ordinal = u16le(b, ordinals + i * 2)
          named.set(ordinal, cstr(b, rvaToOffset(nameRva), 256))
        }
      }
      if (functions >= 0) {
        for (let i = 0; i < Math.min(functionCount, 65535); i += 1) {
          const rva = u32le(b, functions + i * 4)
          if (rva === 0) continue
          const name = named.get(i) ?? ''
          const forward = rva >= exportDir.rva && rva < exportDir.rva + exportDir.size ? cstr(b, rvaToOffset(rva), 256) : ''
          exports.push({ ordinal: base + i, name, rva: forward ? 0 : rva, forward })
        }
      }
    }
  }

  const deps = [...new Set(imports.map((item) => item.module).filter(Boolean))]

  let pdb = ''
  const debugDir = directories[6] ?? { rva: 0, size: 0 }
  if (debugDir.rva > 0) {
    const table = rvaToOffset(debugDir.rva)
    if (table >= 0) {
      for (let i = 0; i < Math.min(Math.floor(debugDir.size / 28), 64); i += 1) {
        const at = table + i * 28
        const type = u32le(b, at + 12)
        const size = u32le(b, at + 16)
        const pointer = u32le(b, at + 24)
        if (type === 2 && size >= 24 && pointer + 24 <= b.length && b.toString('ascii', pointer, pointer + 4) === 'RSDS') {
          pdb = cstr(b, pointer + 24, 512)
          break
        }
      }
    }
  }

  const signatureDir = directories[4] ?? { rva: 0, size: 0 }
  const signature = signatureDir.size > 0 && signatureDir.rva + signatureDir.size <= b.length
    ? { present: true, offset: signatureDir.rva, size: signatureDir.size }
    : { present: false, offset: 0, size: 0 }

  const resourceDir = directories[2] ?? { rva: 0, size: 0 }
  const resources = resourceDir.rva > 0
    ? parsePeResources(b, rvaToOffset, resourceDir)
    : { present: false, typeCount: 0, entries: 0, version: null, icons: null, manifest: null }

  const lastEnd = sections.reduce((max, section) => Math.max(max, section.raw_pointer + section.raw_size), headerSize)
  const overlay = lastEnd < b.length ? { offset: lastEnd, size: b.length - lastEnd } : { offset: lastEnd, size: 0 }

  return {
    format: 'PE', family: 'pe', bits, endian: 'LE',
    kind: peKind(characteristics), machine, machine_name: PE_MACHINE[machine] ?? `0x${machine.toString(16)}`,
    entry: imageBase + entry, entry_rva: entry,
    image_base: imageBase, image_size: imageSize, header_size: headerSize,
    section_alignment: sectionAlignment, file_alignment: fileAlignment,
    timestamp, timestamp_iso: timestamp > 0 ? new Date(timestamp * 1000).toISOString() : '',
    subsystem, subsystem_name: PE_SUBSYSTEM[subsystem] ?? String(subsystem),
    dll_characteristics: dllCharacteristics,
    characteristics,
    sections, imports, exports, deps,
    symbols: [],
    build: { build_id: '', comment: '', pdb, uuid: '' },
    directories: directories.map((dir, index) => ({ index, rva: dir.rva, size: dir.size })),
    resources,
    signature,
    overlay,
    counts: {
      sections: sections.length, imports: imports.length, exports: exports.length,
      deps: deps.length, symbols: 0, resources: resources.entries,
    },
  }
}

function readResourceString(b, offset) {
  if (offset < 0 || offset >= b.length) return ''
  const length = u16le(b, offset)
  const start = offset + 2
  return b.toString('utf16le', start, Math.min(b.length, start + length * 2))
}

function readUtf16(b, offset, length) {
  return b.toString('utf16le', offset, Math.min(b.length, offset + Math.max(0, length)))
}

function formatVersion(ms, ls) {
  return `${(ms >>> 16) & 0xffff}.${ms & 0xffff}.${(ls >>> 16) & 0xffff}.${ls & 0xffff}`
}

function versionBlock(b, start, limit) {
  if (start + 6 > limit) return null
  const length = u16le(b, start)
  const valueLength = u16le(b, start + 2)
  const type = u16le(b, start + 4)
  if (length < 6 || start + length > limit) return null
  let keyEnd = start + 6
  while (keyEnd + 1 < start + length && !(b[keyEnd] === 0 && b[keyEnd + 1] === 0)) keyEnd += 2
  const key = b.toString('utf16le', start + 6, keyEnd)
  const valueOffset = align4(keyEnd + 2)
  const valueSize = type === 1 ? valueLength * 2 : valueLength
  const children = valueLength > 0 ? align4(valueOffset + valueSize) : valueOffset
  return { key, type, start, length, valueOffset, valueSize, children, next: align4(start + length) }
}

function parseVersionInfo(b, offset, size) {
  const end = Math.min(b.length, offset + size)
  const root = versionBlock(b, offset, end)
  if (!root) return null
  const result = { strings: {}, fixed: null, translation: '', tables: [] }
  if (root.valueSize >= 52) {
    const at = root.valueOffset
    const fixed = {
      signature: u32le(b, at),
      structVersion: u32le(b, at + 4),
      fileVersionMS: u32le(b, at + 8),
      fileVersionLS: u32le(b, at + 12),
      productVersionMS: u32le(b, at + 16),
      productVersionLS: u32le(b, at + 20),
      fileFlagsMask: u32le(b, at + 24),
      fileFlags: u32le(b, at + 28),
      fileOS: u32le(b, at + 32),
      fileType: u32le(b, at + 36),
      fileSubtype: u32le(b, at + 40),
      fileDateMS: u32le(b, at + 44),
      fileDateLS: u32le(b, at + 48),
    }
    fixed.fileVersion = formatVersion(fixed.fileVersionMS, fixed.fileVersionLS)
    fixed.productVersion = formatVersion(fixed.productVersionMS, fixed.productVersionLS)
    result.fixed = fixed
  }
  let cursor = root.children
  while (cursor + 6 <= end) {
    const child = versionBlock(b, cursor, end)
    if (!child) break
    if (child.key === 'StringFileInfo') {
      let tableCursor = child.children
      while (tableCursor + 6 <= child.next) {
        const table = versionBlock(b, tableCursor, child.next)
        if (!table) break
        if (/^[0-9a-fA-F]{8}$/u.test(table.key)) result.translation = table.key
        const strings = {}
        let stringCursor = table.children
        while (stringCursor + 6 <= table.next) {
          const item = versionBlock(b, stringCursor, table.next)
          if (!item) break
          if (item.key.length > 0) {
            const value = readUtf16(b, item.valueOffset, item.valueSize).replace(/\0+$/u, '')
            strings[item.key] = value
            if (!(item.key in result.strings)) result.strings[item.key] = value
          }
          stringCursor = item.next
        }
        if (Object.keys(strings).length > 0) result.tables.push({ translation: /^[0-9a-fA-F]{8}$/u.test(table.key) ? table.key : '', strings })
        tableCursor = table.next
      }
    }
    cursor = child.next
  }
  return result
}

function decodeManifestText(buffer) {
  if (buffer.length >= 2 && buffer[0] === 0xff && buffer[1] === 0xfe) return buffer.toString('utf16le', 2)
  if (buffer.length >= 2 && buffer[0] === 0xfe && buffer[1] === 0xff) {
    const swapped = Buffer.from(buffer.subarray(2))
    swapped.swap16()
    return swapped.toString('utf16le')
  }
  return buffer.toString('utf8').replace(/^\uFEFF/u, '')
}

function parseManifest(b, offset, size) {
  const raw = decodeManifestText(b.subarray(offset, Math.min(b.length, offset + size)))
  const execution = /<requestedExecutionLevel\b([^>]*)\/?>/iu.exec(raw)?.[1] ?? ''
  const identity = /<assemblyIdentity\b([^>]*)\/?>/iu.exec(raw)?.[1] ?? ''
  return {
    raw: raw.slice(0, 65536),
    requestedExecutionLevel: /\blevel="([^"]+)"/iu.exec(execution)?.[1] ?? '',
    uiAccess: /\buiAccess="([^"]+)"/iu.exec(execution)?.[1] ?? '',
    dpiAware: /<(?:[\w.-]+:)?dpiAware[^>]*>\s*([^<]+?)\s*<\/(?:[\w.-]+:)?dpiAware>/iu.exec(raw)?.[1] ?? '',
    dpiAwareness: /<(?:[\w.-]+:)?dpiAwareness[^>]*>\s*([^<]+?)\s*<\/(?:[\w.-]+:)?dpiAwareness>/iu.exec(raw)?.[1] ?? '',
    supportedOS: [...raw.matchAll(/<supportedOS\b[^>]*\bId="([^"]+)"/giu)].map((match) => match[1]),
    assemblyIdentity: {
      name: /\bname="([^"]+)"/iu.exec(identity)?.[1] ?? '',
      version: /\bversion="([^"]+)"/iu.exec(identity)?.[1] ?? '',
    },
    longPathAware: /<longPathAware>\s*(true|false)\s*<\/longPathAware>/iu.exec(raw)?.[1] ?? '',
    activeCodePage: /<activeCodePage>\s*([^<]+?)\s*<\/activeCodePage>/iu.exec(raw)?.[1] ?? '',
  }
}

function buildIconResource(b, resources) {
  const group = resources.find((item) => item.type === 14)
  if (!group) return null
  const data = b.subarray(group.offset, Math.min(b.length, group.offset + group.size))
  if (data.length < 6) return null
  const count = u16le(data, 4)
  const iconMap = new Map(resources.filter((item) => item.type === 3).map((item) => [item.name, item]))
  const entries = []
  for (let index = 0; index < count; index += 1) {
    const at = 6 + index * 14
    if (at + 14 > data.length) break
    entries.push({
      width: data[at] || 256,
      height: data[at + 1] || 256,
      colors: data[at + 2],
      planes: u16le(data, at + 4),
      bitCount: u16le(data, at + 6),
      bytes: u32le(data, at + 8),
      id: u16le(data, at + 12),
    })
  }
  const chosen = entries.filter((entry) => iconMap.has(entry.id))
  if (chosen.length === 0) return { count: 0, entries, bytes: 0, ico: '' }
  const header = Buffer.alloc(6)
  header.writeUInt16LE(0, 0)
  header.writeUInt16LE(1, 2)
  header.writeUInt16LE(chosen.length, 4)
  const directories = []
  const payloads = []
  let offset = 6 + 16 * chosen.length
  for (const entry of chosen) {
    const resource = iconMap.get(entry.id)
    const payload = b.subarray(resource.offset, Math.min(b.length, resource.offset + resource.size))
    const directory = Buffer.alloc(16)
    directory[0] = entry.width >= 256 ? 0 : entry.width
    directory[1] = entry.height >= 256 ? 0 : entry.height
    directory[2] = entry.colors
    directory.writeUInt16LE(entry.planes, 4)
    directory.writeUInt16LE(entry.bitCount, 6)
    directory.writeUInt32LE(payload.length, 8)
    directory.writeUInt32LE(offset, 12)
    directories.push(directory)
    payloads.push(payload)
    offset += payload.length
  }
  const ico = Buffer.concat([header, ...directories, ...payloads])
  return { count: chosen.length, entries, bytes: ico.length, ico: ico.length <= 524288 ? ico.toString('base64') : '' }
}

function parsePeResources(b, rvaToOffset, directory) {
  const base = rvaToOffset(directory.rva)
  const resources = []
  if (base >= 0) {
    const visit = (offset, pathParts, depth) => {
      if (depth > 5 || offset < 0 || offset + 16 > b.length) return
      const named = u16le(b, offset + 12)
      const ids = u16le(b, offset + 14)
      const total = named + ids
      for (let index = 0; index < total; index += 1) {
        const entry = offset + 16 + index * 8
        if (entry + 8 > b.length) break
        const nameField = u32le(b, entry)
        const dataField = u32le(b, entry + 4)
        const name = (nameField & 0x80000000) !== 0
          ? readResourceString(b, base + (nameField & 0x7fffffff))
          : nameField
        if ((dataField & 0x80000000) !== 0) {
          visit(base + (dataField & 0x7fffffff), [...pathParts, name], depth + 1)
        } else {
          const dataEntry = base + dataField
          if (dataEntry + 16 > b.length) continue
          const rva = u32le(b, dataEntry)
          const size = u32le(b, dataEntry + 4)
          const codePage = u32le(b, dataEntry + 8)
          const offset = rvaToOffset(rva)
          if (offset >= 0 && size > 0 && offset + size <= b.length) {
            resources.push({ type: pathParts[0], name: pathParts[1], language: pathParts[2] ?? 0, offset, size, codePage })
          }
        }
      }
    }
    visit(base, [], 0)
  }
  const typeCount = new Set(resources.map((item) => item.type)).size
  const versionResource = resources.find((item) => item.type === 16)
  const manifestResource = resources.find((item) => item.type === 24)
  const typeName = (type) => PE_RESOURCE_TYPES.get(Number(type)) ?? (typeof type === 'string' ? type : `type-${type}`)
  const items = resources.map((item) => ({
    type: item.type,
    typeName: typeName(item.type),
    name: typeof item.name === 'string' ? item.name : `#${item.name}`,
    nameValue: item.name,
    language: item.language,
    offset: item.offset,
    size: item.size,
    codePage: item.codePage,
  }))
  const grouped = new Map()
  for (const item of items) {
    const group = grouped.get(item.type) ?? { typeId: item.type, typeName: item.typeName, count: 0, languages: new Set() }
    group.count += 1
    group.languages.add(item.language)
    grouped.set(item.type, group)
  }
  const list = [...grouped.values()].map((group) => ({ ...group, languages: [...group.languages].sort((a, c) => a - c) })).sort((a, c) => a.typeId - c.typeId)
  return {
    present: resources.length > 0,
    typeCount,
    entries: resources.length,
    items,
    list,
    version: versionResource ? parseVersionInfo(b, versionResource.offset, versionResource.size) : null,
    icons: buildIconResource(b, resources),
    manifest: manifestResource ? parseManifest(b, manifestResource.offset, manifestResource.size) : null,
  }
}

function peSectionFlags(flags) {
  const names = []
  if (flags & 0x00000008) names.push('no-pad')
  if (flags & 0x00000020) names.push('code')
  if (flags & 0x00000040) names.push('initialized-data')
  if (flags & 0x00000080) names.push('uninitialized-data')
  if (flags & 0x00000100) names.push('link-other')
  if (flags & 0x00000200) names.push('link-info')
  if (flags & 0x00000800) names.push('link-remove')
  if (flags & 0x00001000) names.push('link-comdat')
  if (flags & 0x00004000) names.push('no-defer-spec-exc')
  if (flags & 0x00008000) names.push('gprel')
  if (flags & 0x02000000) names.push('mem-discardable')
  if (flags & 0x04000000) names.push('mem-not-cached')
  if (flags & 0x08000000) names.push('mem-not-paged')
  if (flags & 0x10000000) names.push('mem-shared')
  if (flags & 0x20000000) names.push('mem-execute')
  if (flags & 0x40000000) names.push('mem-read')
  if (flags & 0x80000000) names.push('mem-write')
  return names.join(',')
}

function elfReader(b, little) {
  return little
    ? { u16: (o) => u16le(b, o), u32: (o) => u32le(b, o), u64: (o) => u64le(b, o) }
    : { u16: (o) => u16be(b, o), u32: (o) => u32be(b, o), u64: (o) => u64be(b, o) }
}

function parseElf(b) {
  const bits = b[4] === 2 ? 64 : 32
  const little = b[5] !== 2
  const r = elfReader(b, little)
  if (b.length < (bits === 64 ? 64 : 52)) throw new Error('ELF header truncated')
  const type = r.u16(16)
  const machine = r.u16(18)
  const entry = Number(bits === 64 ? r.u64(24) : BigInt(r.u32(24)))
  const phoff = Number(bits === 64 ? r.u64(32) : BigInt(r.u32(28)))
  const shoff = Number(bits === 64 ? r.u64(40) : BigInt(r.u32(32)))
  const flags = r.u32(bits === 64 ? 48 : 36)
  const ehsize = r.u16(bits === 64 ? 52 : 40)
  const phentsize = r.u16(bits === 64 ? 54 : 42)
  const phnum = r.u16(bits === 64 ? 56 : 44)
  const shentsize = r.u16(bits === 64 ? 58 : 46)
  const shnum = r.u16(bits === 64 ? 60 : 48)
  const shstrndx = r.u16(bits === 64 ? 62 : 50)
  const osabi = b[7]

  const rawSections = []
  for (let i = 0; i < shnum; i += 1) {
    const at = shoff + i * shentsize
    if (at + shentsize > b.length) break
    rawSections.push({
      name_offset: r.u32(at),
      type: r.u32(at + 4),
      flags: bits === 64 ? r.u64(at + 8) : BigInt(r.u32(at + 8)),
      addr: Number(bits === 64 ? r.u64(at + 16) : BigInt(r.u32(at + 12))),
      offset: Number(bits === 64 ? r.u64(at + 24) : BigInt(r.u32(at + 16))),
      size: Number(bits === 64 ? r.u64(at + 32) : BigInt(r.u32(at + 20))),
      link: r.u32(at + (bits === 64 ? 40 : 24)),
      info: r.u32(at + (bits === 64 ? 44 : 28)),
      align: Number(bits === 64 ? r.u64(at + 48) : BigInt(r.u32(at + 32))),
      entry_size: Number(bits === 64 ? r.u64(at + 56) : BigInt(r.u32(at + 36))),
    })
  }
  const shstr = rawSections[shstrndx]
  const sections = rawSections.map((section, index) => {
    const rawName = shstr && shstr.offset + section.name_offset < b.length ? cstr(b, shstr.offset + section.name_offset, 256) : ''
    const name = rawName || (section.type === 0 ? '(null)' : '')
    return {
      index, name,
      type: elfSectionType(section.type),
      type_id: section.type,
      flags: Number(section.flags),
      flags_text: elfSectionFlags(Number(section.flags)),
      addr: section.addr,
      offset: section.offset,
      size: section.size,
      link: section.link,
      info: section.info,
      align: section.align,
      entry_size: section.entry_size,
      entropy: section.size > 0 ? entropy(b, section.offset, Math.min(section.size, b.length - section.offset)) : 0,
    }
  })

  const segments = []
  for (let i = 0; i < phnum; i += 1) {
    const at = phoff + i * phentsize
    if (at + phentsize > b.length) break
    const pType = r.u32(at)
    segments.push({
      index: i,
      type: elfSegmentType(pType),
      type_id: pType,
      flags: r.u32(at + (bits === 64 ? 4 : 24)),
      offset: Number(bits === 64 ? r.u64(at + 8) : BigInt(r.u32(at + 4))),
      vaddr: Number(bits === 64 ? r.u64(at + 16) : BigInt(r.u32(at + 8))),
      paddr: Number(bits === 64 ? r.u64(at + 24) : BigInt(r.u32(at + 12))),
      filesz: Number(bits === 64 ? r.u64(at + 32) : BigInt(r.u32(at + 16))),
      memsz: Number(bits === 64 ? r.u64(at + 40) : BigInt(r.u32(at + 20))),
      align: Number(bits === 64 ? r.u64(at + 48) : BigInt(r.u32(at + 28))),
    })
  }

  const dynamic = sections.find((section) => section.type_id === 6)
  let soname = ''
  let rpath = ''
  let runpath = ''
  const deps = []
  if (dynamic) {
    const strtab = sections[dynamic.link]
    const str = (offset) => strtab && strtab.offset + offset < b.length ? cstr(b, strtab.offset + offset, 512) : ''
    const entrySize = dynamic.entry_size || (bits === 64 ? 16 : 8)
    for (let offset = dynamic.offset; offset + entrySize <= Math.min(b.length, dynamic.offset + dynamic.size); offset += entrySize) {
      const tag = Number(bits === 64 ? r.u64(offset) : BigInt(r.u32(offset)))
      const value = bits === 64 ? r.u64(offset + 8) : BigInt(r.u32(offset + 4))
      if (tag === 1) deps.push(str(Number(value)))
      else if (tag === 14) soname = str(Number(value))
      else if (tag === 15) rpath = str(Number(value))
      else if (tag === 29) runpath = str(Number(value))
      else if (tag === 0) break
    }
  }

  const symbols = []
  for (const section of sections) {
    if (section.type_id !== 2 && section.type_id !== 11) continue
    const strtab = sections[section.link]
    const entrySize = section.entry_size || (bits === 64 ? 24 : 16)
    const limit = Math.min(Math.floor(section.size / entrySize), 20000)
    for (let i = 0; i < limit; i += 1) {
      const at = section.offset + i * entrySize
      if (at + entrySize > b.length) break
      const nameOffset = r.u32(at)
      const info = b[at + (bits === 64 ? 4 : 12)]
      const other = b[at + (bits === 64 ? 5 : 13)]
      const shndx = r.u16(at + (bits === 64 ? 6 : 14))
      const value = Number(bits === 64 ? r.u64(at + 8) : BigInt(r.u32(at + 4)))
      const size = Number(bits === 64 ? r.u64(at + 16) : BigInt(r.u32(at + 8)))
      const name = strtab && strtab.offset + nameOffset < b.length ? cstr(b, strtab.offset + nameOffset, 256) : ''
      symbols.push({
        name,
        value,
        size,
        bind: elfSymbolBind(info >> 4),
        type: elfSymbolType(info & 0xf),
        visibility: elfVisibility(other & 0x3),
        section: shndx,
        source: section.type_id === 11 ? 'dynsym' : 'symtab',
      })
    }
  }

  let buildId = ''
  let comment = ''
  for (const section of sections) {
    if (section.name === '.comment') comment = b.toString('utf8', section.offset, Math.min(b.length, section.offset + section.size)).replace(/\0/gu, ' ').trim()
    if (section.type_id !== 7) continue
    let offset = section.offset
    const end = Math.min(b.length, section.offset + section.size)
    while (offset + 12 <= end) {
      const namesz = r.u32(offset)
      const descsz = r.u32(offset + 4)
      const noteType = r.u32(offset + 8)
      const name = cstr(b, offset + 12, 64).replace(/\0/gu, '')
      const descOffset = offset + 12 + align4(namesz)
      if (noteType === 3 && name === 'GNU' && descsz > 0 && descsz <= 64) {
        buildId = b.toString('hex', descOffset, Math.min(end, descOffset + descsz))
      }
      offset = descOffset + align4(descsz)
    }
  }

  const kinds = { 1: 'relocatable', 2: 'executable', 3: 'shared', 4: 'core' }
  return {
    format: 'ELF', family: 'elf', bits, endian: little ? 'LE' : 'BE',
    kind: kinds[type] ?? `type-${type}`, machine, machine_name: ELF_MACHINE[machine] ?? `0x${machine.toString(16)}`,
    entry, entry_rva: entry, image_base: 0, image_size: 0, header_size: ehsize,
    osabi, flags, sections, segments, imports: [], exports: [], deps: [...new Set(deps.filter(Boolean))],
    soname, rpath, runpath, symbols,
    build: { build_id: buildId, comment, pdb: '', uuid: '' },
    directories: [],
    resources: { present: false, types: 0 },
    signature: { present: false, offset: 0, size: 0 },
    overlay: { offset: 0, size: 0 },
    counts: { sections: sections.length, segments: segments.length, symbols: symbols.length, deps: new Set(deps.filter(Boolean)).size, imports: 0, exports: 0 },
  }
}

function parseMachO(b) {
  let little = true
  let is64 = false
  let magic = b.readUInt32BE(0)
  if (magic === 0xfeedface) { little = false; is64 = false }
  else if (magic === 0xfeedfacf) { little = false; is64 = true }
  else if (magic === 0xcefaedfe) { little = true; is64 = false }
  else if (magic === 0xcffaedfe) { little = true; is64 = true }
  else throw new Error('Mach-O magic not found')
  const read = little ? { u32: (o) => u32le(b, o), u64: (o) => u64le(b, o) } : { u32: (o) => u32be(b, o), u64: (o) => u64be(b, o) }
  const cputype = read.u32(4)
  const cpusubtype = read.u32(8)
  const filetype = read.u32(12)
  const ncmds = read.u32(16)
  const sizeofcmds = read.u32(20)
  const flags = read.u32(24)
  const headerSize = is64 ? 32 : 28

  const sections = []
  const dylibs = []
  const rpaths = []
  let uuid = ''
  let entryOffset = 0
  let symtab = null
  let cursor = headerSize
  for (let i = 0; i < ncmds; i += 1) {
    if (cursor + 8 > b.length) break
    const cmd = read.u32(cursor)
    const cmdsize = read.u32(cursor + 4)
    if (cmdsize < 8 || cursor + cmdsize > b.length) break
    if (cmd === 0x1 || cmd === 0x19) {
      const segname = ascii(b, cursor + 8, 16)
      const nsects = read.u32(cursor + (is64 ? 64 : 48))
      let sectionCursor = cursor + (is64 ? 72 : 56)
      for (let j = 0; j < nsects; j += 1) {
        if (sectionCursor + (is64 ? 80 : 68) > b.length) break
        sections.push({
          segment: segname,
          name: ascii(b, sectionCursor, 16),
          addr: Number(is64 ? read.u64(sectionCursor + 32) : BigInt(read.u32(sectionCursor + 32))),
          size: Number(is64 ? read.u64(sectionCursor + 40) : BigInt(read.u32(sectionCursor + 36))),
          offset: read.u32(sectionCursor + (is64 ? 48 : 40)),
          align: read.u32(sectionCursor + (is64 ? 52 : 44)),
          flags: read.u32(sectionCursor + (is64 ? 64 : 56)),
        })
        sectionCursor += is64 ? 80 : 68
      }
    } else if (cmd === 0xc || cmd === 0xd || cmd === 0x80000018 || cmd === 0x8000001f) {
      const nameOffset = read.u32(cursor + 8)
      dylibs.push(cstr(b, cursor + nameOffset, 512))
    } else if (cmd === 0x8000001c) {
      const nameOffset = read.u32(cursor + 8)
      rpaths.push(cstr(b, cursor + nameOffset, 512))
    } else if (cmd === 0x1b) {
      const raw = b.toString('hex', cursor + 8, Math.min(b.length, cursor + 24))
      uuid = raw.length === 32 ? `${raw.slice(0, 8)}-${raw.slice(8, 12)}-${raw.slice(12, 16)}-${raw.slice(16, 20)}-${raw.slice(20)}` : ''
    } else if (cmd === 0x80000028) {
      entryOffset = Number(read.u64(cursor + 8))
    } else if (cmd === 0x2) {
      symtab = { symoff: read.u32(cursor + 8), nsyms: read.u32(cursor + 12), stroff: read.u32(cursor + 16), strsize: read.u32(cursor + 20) }
    }
    cursor += cmdsize
  }

  const symbols = []
  if (symtab) {
    const entrySize = is64 ? 16 : 12
    const limit = Math.min(symtab.nsyms, 20000)
    for (let i = 0; i < limit; i += 1) {
      const at = symtab.symoff + i * entrySize
      if (at + entrySize > b.length) break
      const stringIndex = read.u32(at)
      const type = b[at + 4]
      const section = b[at + 5]
      const description = read.u32(at + 6)
      const value = Number(is64 ? read.u64(at + 8) : BigInt(read.u32(at + 8)))
      const name = cstr(b, symtab.stroff + stringIndex, 256)
      symbols.push({
        name, value, type: (type & 0x0e) === 0 ? 'undefined' : (type & 0x0e) === 0x02 ? 'section' : 'defined',
        bind: (type & 0x01) !== 0 ? 'external' : 'local',
        section, description, source: 'symtab',
      })
    }
  }

  const kinds = { 1: 'relocatable', 2: 'executable', 3: 'shared', 4: 'core', 6: 'dylib', 8: 'bundle' }
  return {
    format: 'Mach-O', family: 'macho', bits: is64 ? 64 : 32, endian: little ? 'LE' : 'BE',
    kind: kinds[filetype] ?? `type-${filetype}`, machine: cputype, machine_name: MACHO_CPU[cputype] ?? `0x${cputype.toString(16)}`,
    cpu_subtype: cpusubtype, entry: entryOffset, entry_rva: entryOffset, image_base: 0, image_size: 0, header_size: headerSize,
    sections, imports: [], exports: [], deps: [...new Set(dylibs.filter(Boolean))], rpaths,
    symbols, build: { build_id: uuid, comment: '', pdb: '', uuid },
    flags, ncmds, sizeofcmds,
    directories: [], resources: { present: false, types: 0 }, signature: { present: false, offset: 0, size: 0 },
    overlay: { offset: 0, size: 0 },
    counts: { sections: sections.length, symbols: symbols.length, deps: new Set(dylibs.filter(Boolean)).size, imports: 0, exports: 0 },
  }
}

function parseFatMachO(b) {
  const little = b.readUInt32BE(0) === 0xbebafeca
  const read = little ? { u32: (o) => u32le(b, o), u64: (o) => u64le(b, o) } : { u32: (o) => u32be(b, o), u64: (o) => u64be(b, o) }
  const is64 = b.readUInt32BE(0) === 0xcafebabf || b.readUInt32BE(0) === 0xbfbafeca
  const count = read.u32(4)
  const stride = is64 ? 32 : 20
  const architectures = []
  for (let i = 0; i < Math.min(count, 32); i += 1) {
    const at = 8 + i * stride
    if (at + stride > b.length) break
    const cputype = read.u32(at)
    const cpusubtype = read.u32(at + 4)
    const offset = is64 ? Number(read.u64(at + 8)) : read.u32(at + 8)
    const size = is64 ? Number(read.u64(at + 16)) : read.u32(at + 12)
    architectures.push({ index: i, cputype, cpu_name: MACHO_CPU[cputype] ?? `0x${cputype.toString(16)}`, cpusubtype, offset, size })
  }
  let first = null
  for (const architecture of architectures) {
    let slice = null
    try {
      slice = parseMachO(b.subarray(architecture.offset, architecture.offset + architecture.size))
      architecture.details = {
        format: slice.format,
        bits: slice.bits,
        kind: slice.kind,
        machine_name: slice.machine_name,
        entry: slice.entry,
        sections: slice.sections.length,
        deps: slice.deps,
        uuid: slice.build.uuid,
      }
    } catch {
      architecture.details = null
    }
    if (architecture.index === 0) first = slice
  }
  return {
    format: 'Mach-O fat', family: 'macho-fat', bits: 64, endian: little ? 'LE' : 'BE',
    kind: 'universal', machine: 0, machine_name: 'universal', entry: first?.entry ?? 0, entry_rva: first?.entry_rva ?? 0,
    sections: first?.sections ?? [], imports: [], exports: [], deps: first?.deps ?? [], symbols: first?.symbols ?? [],
    build: first?.build ?? { build_id: '', comment: '', pdb: '', uuid: '' },
    architectures, directories: [], resources: { present: false, types: 0 }, signature: { present: false, offset: 0, size: 0 },
    overlay: { offset: 0, size: 0 },
    counts: { sections: first?.sections.length ?? 0, symbols: first?.symbols.length ?? 0, deps: first?.deps.length ?? 0, architectures: architectures.length },
  }
}

const PE_DIRECTORIES = ['export', 'import', 'resource', 'exception', 'certificate', 'relocation', 'debug', 'architecture', 'global-pointer', 'tls', 'load-config', 'bound-import', 'iat', 'delay-import', 'clr', 'reserved']
const PE_CHARACTERISTICS = new Map([
  [0x0001, 'relocs-stripped'], [0x0002, 'executable-image'], [0x0004, 'line-numbers-stripped'],
  [0x0008, 'local-symbols-stripped'], [0x0010, 'aggressive-ws-trim'], [0x0020, 'large-address-aware'],
  [0x0080, 'bytes-reversed-lo'], [0x0100, '32bit-machine'], [0x0200, 'debug-stripped'],
  [0x0400, 'removable-run-from-swap'], [0x0800, 'net-run-from-swap'], [0x1000, 'system'],
  [0x2000, 'dll'], [0x4000, 'up-system-only'], [0x8000, 'bytes-reversed-hi'],
])
const PE_DLL_CHARACTERISTICS = new Map([
  [0x0020, 'high-entropy-va'], [0x0040, 'dynamic-base-aslr'], [0x0080, 'force-integrity'],
  [0x0100, 'nx-compatible-dep'], [0x0200, 'no-isolation'], [0x0400, 'no-seh'], [0x0800, 'no-bind'],
  [0x1000, 'appcontainer'], [0x2000, 'wdm-driver'], [0x4000, 'guard-cf'], [0x8000, 'terminal-server-aware'],
])
const PE_RESOURCE_TYPES = new Map([
  [1, 'cursor'], [2, 'bitmap'], [3, 'icon'], [4, 'menu'], [5, 'dialog'], [6, 'string'], [7, 'font'],
  [8, 'accelerator'], [9, 'rcdata'], [10, 'message-table'], [11, 'group-cursor'], [12, 'group-icon'],
  [14, 'version'], [16, 'manifest'], [24, 'manifest'],
])

function flagsFrom(value, table) {
  const names = []
  for (const [flag, label] of table) if (value & flag) names.push(label)
  return names
}

function peChecksum(b, checksumOffset) {
  let sum = 0
  const length = b.length
  for (let offset = 0; offset + 1 < length; offset += 2) {
    if (offset === checksumOffset || offset === checksumOffset + 2) continue
    sum += b.readUInt16LE(offset)
    sum = (sum & 0xffff) + (sum >>> 16)
  }
  if (length % 2 === 1) {
    sum += b[length - 1]
    sum = (sum & 0xffff) + (sum >>> 16)
  }
  sum = (sum & 0xffff) + (sum >>> 16)
  return (sum + length) >>> 0
}

function parseRichHeader(b, peOffset) {
  let rich = -1
  for (let offset = peOffset - 4; offset >= 0x40; offset -= 4) {
    if (b.toString('ascii', offset, offset + 4) === 'Rich') { rich = offset; break }
  }
  const dans = b.indexOf('DanS', 0, 'ascii')
  if (rich < 0 || dans < 0 || dans >= peOffset || rich <= dans) return null
  const entries = []
  const builds = new Set()
  for (let offset = dans + 16; offset + 8 <= rich; offset += 8) {
    const compound = u32le(b, offset)
    const count = u32le(b, offset + 4)
    if (compound === 0 && count === 0) continue
    const build = compound >>> 16
    const tool = compound & 0xffff
    if (build === 0) continue
    builds.add(build)
    entries.push({ build, tool, count })
  }
  return { entries: entries.slice(0, 256), builds: [...builds].sort((a, c) => a - c), checksum: u32le(b, rich + 4) }
}

function peRvaToOffset(parsed, rva) {
  if (rva < parsed.header_size) return rva
  for (const section of parsed.sections) {
    const span = Math.max(section.virtual_size, section.raw_size)
    if (rva >= section.virtual_address && rva < section.virtual_address + span) return section.raw_pointer + (rva - section.virtual_address)
  }
  return -1
}

function parseDelayImports(b, parsed) {
  const directory = parsed.directories.find((item) => item.index === 13) ?? { rva: 0, size: 0 }
  if (directory.rva === 0) return { present: false, modules: [], count: 0 }
  const table = peRvaToOffset(parsed, directory.rva)
  if (table < 0) return { present: false, modules: [], count: 0 }
  const modules = []
  for (let index = 0; index < 256; index += 1) {
    const base = table + index * 32
    if (base + 32 > b.length) break
    const attributes = u32le(b, base)
    const nameRva = u32le(b, base + 4)
    const importNameTable = u32le(b, base + 16)
    if (nameRva === 0) break
    const module = cstr(b, peRvaToOffset(parsed, nameRva), 256)
    const names = []
    const thunk = peRvaToOffset(parsed, importNameTable)
    if (thunk >= 0) {
      for (let slot = 0; slot < 2048; slot += 1) {
        const at = thunk + slot * 4
        if (at + 4 > b.length) break
        const value = u32le(b, at)
        if (value === 0) break
        if ((value & 0x80000000) !== 0) names.push(`#${value & 0xffff}`)
        else names.push(cstr(b, peRvaToOffset(parsed, value & 0x7fffffff) + 2, 256))
      }
    }
    modules.push({ module, imports: names.length, ordinalImports: names.filter((name) => name.startsWith('#')).length, attributes })
  }
  return { present: true, modules, count: modules.reduce((total, module) => total + module.imports, 0) }
}

function parseRelocations(b, parsed) {
  const directory = parsed.directories.find((item) => item.index === 5) ?? { rva: 0, size: 0 }
  if (directory.rva === 0) return { present: false, blocks: 0, entries: 0 }
  let offset = peRvaToOffset(parsed, directory.rva)
  if (offset < 0) return { present: false, blocks: 0, entries: 0 }
  let blocks = 0
  let entries = 0
  const end = Math.min(b.length, offset + directory.size)
  while (offset + 8 <= end && blocks < 100000) {
    const blockSize = u32le(b, offset + 4)
    if (blockSize < 8 || offset + blockSize > end) break
    blocks += 1
    entries += (blockSize - 8) / 2
    offset += blockSize
  }
  return { present: true, blocks, entries }
}

const DOTNET_TABLE_NAMES = [
  'Module', 'TypeRef', 'TypeDef', 'FieldPtr', 'Field', 'MethodPtr', 'MethodDef', 'ParamPtr', 'Param',
  'InterfaceImpl', 'MemberRef', 'Constant', 'CustomAttribute', 'FieldMarshal', 'DeclSecurity', 'ClassLayout',
  'FieldLayout', 'StandAloneSig', 'EventMap', 'EventPtr', 'Event', 'PropertyMap', 'PropertyPtr', 'Property',
  'MethodSemantics', 'MethodImpl', 'ModuleRef', 'TypeSpec', 'ImplMap', 'FieldRVA', 'ENCLog', 'ENCMap',
  'Assembly', 'AssemblyProcessor', 'AssemblyOS', 'AssemblyRef', 'AssemblyRefProcessor', 'AssemblyRefOS',
  'File', 'ExportedType', 'ManifestResource', 'NestedClass', 'GenericParam', 'MethodSpec', 'GenericParamConstraint',
]

function parseDotnet(b, parsed) {
  const directory = parsed.directories.find((item) => item.index === 14) ?? { rva: 0, size: 0 }
  if (directory.rva === 0) return { present: false }
  const header = peRvaToOffset(parsed, directory.rva)
  if (header < 0 || header + 24 > b.length) return { present: false }
  const metadataRva = u32le(b, header + 8)
  const metadataSize = u32le(b, header + 12)
  const result = {
    present: true,
    runtimeVersion: `${u16le(b, header + 4)}.${u16le(b, header + 6)}`,
    flags: u32le(b, header + 16),
    entryPointToken: u32le(b, header + 20),
    metadataSize,
    metadataVersion: '',
    streams: [],
    tableCounts: {},
    typeCount: 0,
    methodCount: 0,
  }
  const metadata = peRvaToOffset(parsed, metadataRva)
  if (metadata < 0 || metadata + 20 > b.length || u32le(b, metadata) !== 0x424a5342) return result
  const versionLength = u32le(b, metadata + 12)
  result.metadataVersion = b.toString('utf8', metadata + 16, metadata + 16 + Math.max(0, versionLength)).replace(/\0+$/u, '')
  let cursor = metadata + 16 + versionLength
  cursor += (4 - (versionLength % 4)) % 4
  const streams = u16le(b, cursor + 2)
  cursor += 4
  for (let index = 0; index < streams; index += 1) {
    if (cursor + 8 > b.length) break
    const offset = u32le(b, cursor)
    const size = u32le(b, cursor + 4)
    const name = cstr(b, cursor + 8, 32)
    result.streams.push({ name, offset, size })
    cursor += 8 + Math.ceil((name.length + 1) / 4) * 4
  }
  const tableStream = result.streams.find((stream) => stream.name === '#~' || stream.name === '#-')
  if (tableStream) {
    const table = metadata + tableStream.offset
    const limit = Math.min(b.length, table + tableStream.size)
    if (table >= 0 && table + 24 <= limit) {
      const valid = u64le(b, table + 8)
      let rowCursor = table + 24
      for (let index = 0; index < 64 && rowCursor + 4 <= limit; index += 1) {
        if (((valid >> BigInt(index)) & 1n) === 0n) continue
        const rows = u32le(b, rowCursor)
        rowCursor += 4
        const name = DOTNET_TABLE_NAMES[index]
        if (name && rows > 0) result.tableCounts[name] = rows
      }
      result.typeCount = result.tableCounts.TypeDef ?? 0
      result.methodCount = result.tableCounts.MethodDef ?? 0
    }
  }
  return result
}

function enrichPe(b, parsed) {
  const peOffset = u32le(b, 0x3c)
  const opt = peOffset + 24
  const bits = parsed.bits
  const pe32plus = bits === 64
  const linkerVersion = `${b[opt + 2]}.${b[opt + 3]}`
  const osVersion = `${u16le(b, opt + 40)}.${u16le(b, opt + 44)}`
  const subsystemVersion = `${u16le(b, opt + 48)}.${u16le(b, opt + 50)}`
  const imageVersion = `${u16le(b, opt + 52)}.${u16le(b, opt + 54)}`
  const storedChecksum = u32le(b, opt + 64)
  const computedChecksum = peChecksum(b, opt + 64)
  const dllCharacteristics = u16le(b, opt + 70)
  const platform = {
    os: 'windows',
    subsystem: parsed.subsystem_name,
    osVersion,
    subsystemVersion,
    imageVersion,
    linkerVersion,
    sizeOfCode: u32le(b, opt + 4),
    sizeOfInitializedData: u32le(b, opt + 8),
    sizeOfUninitializedData: u32le(b, opt + 12),
  }
  const checksum = { stored: storedChecksum, computed: computedChecksum, ok: storedChecksum === computedChecksum }
  const security = {
    dllFlags: flagsFrom(dllCharacteristics, PE_DLL_CHARACTERISTICS),
    characteristics: flagsFrom(parsed.characteristics, PE_CHARACTERISTICS),
    aslr: (dllCharacteristics & 0x40) !== 0,
    highEntropyVa: (dllCharacteristics & 0x20) !== 0,
    forceIntegrity: (dllCharacteristics & 0x80) !== 0,
    dep: (dllCharacteristics & 0x100) !== 0,
    noSeh: (dllCharacteristics & 0x400) !== 0,
    guardCf: (dllCharacteristics & 0x4000) !== 0,
    terminalServerAware: (dllCharacteristics & 0x8000) !== 0,
  }
  const authenticode = parseAuthenticode(b, parsed.signature)
  security.authenticode = authenticode
  const moduleMap = new Map()
  for (const item of parsed.imports) {
    const key = item.module.toLowerCase()
    const module = moduleMap.get(key) ?? { module: item.module, imports: 0, ordinalImports: 0 }
    module.imports += 1
    if (item.by_ordinal) module.ordinalImports += 1
    moduleMap.set(key, module)
  }
  const modules = [...moduleMap.values()].sort((a, c) => c.imports - a.imports)
  const delayImports = parseDelayImports(b, parsed)
  const relocations = parseRelocations(b, parsed)
  const dotnet = parseDotnet(b, parsed)
  const richHeader = parseRichHeader(b, peOffset)
  const sectionNames = parsed.sections.map((section) => section.name)
  const runtime = modules.find((module) => /msvcrt|ucrtbase|vcruntime/i.test(module.module))?.module ?? ''
  let compiler = 'unknown'
  if (richHeader && richHeader.builds.length > 0) compiler = 'MSVC (Rich header)'
  else if (parsed.build.pdb) compiler = 'MSVC-compatible (PDB present)'
  else if (runtime) compiler = 'MSVC/tcc/MinGW compatible runtime'
  else if (sectionNames.includes('.pdata')) compiler = 'MSVC-compatible (.pdata present)'
  const toolchain = { linkerVersion, compiler, runtime, richHeader, pdb: parsed.build.pdb }
  const anomalies = []
  if (!checksum.ok) anomalies.push({ severity: 'warn', code: 'PE_CHECKSUM_MISMATCH', message: `stored ${storedChecksum} != computed ${computedChecksum}` })
  if (parsed.timestamp === 0) anomalies.push({ severity: 'warn', code: 'PE_TIMESTAMP_ZERO', message: 'COFF timestamp is zero' })
  for (const section of parsed.sections) {
    const flags = section.flags
    if ((flags & 0x20000000) !== 0 && (flags & 0x80000000) !== 0) anomalies.push({ severity: 'warn', code: 'PE_WRITABLE_EXECUTABLE_SECTION', message: `${section.name} is writable and executable` })
    if (section.entropy >= 7.2 && section.raw_size > 4096) anomalies.push({ severity: 'info', code: 'PE_HIGH_ENTROPY_SECTION', message: `${section.name} entropy ${section.entropy}` })
    if (section.raw_pointer + section.raw_size > b.length) anomalies.push({ severity: 'error', code: 'PE_SECTION_OUT_OF_FILE', message: `${section.name} raw data extends past the file` })
  }
  if (parsed.overlay.size > 0) anomalies.push({ severity: 'info', code: 'PE_OVERLAY', message: `${parsed.overlay.size} bytes after the last section` })
  if (parsed.kind === 'executable' && parsed.imports.length === 0) anomalies.push({ severity: 'info', code: 'PE_NO_IMPORTS', message: 'no import table (static or packed)' })
  if (parsed.kind === 'dll' && parsed.exports.length === 0) anomalies.push({ severity: 'info', code: 'PE_DLL_NO_EXPORTS', message: 'DLL has no export table' })
  if (!parsed.signature.present) anomalies.push({ severity: 'info', code: 'PE_UNSIGNED', message: 'no Authenticode security directory' })
  if (authenticode.present) anomalies.push({ severity: 'info', code: 'PE_AUTHENTICODE', message: `certificate table: ${authenticode.certificates.length} certificate(s), ${authenticode.signerCount} signer(s)` })
  if (dotnet.present) anomalies.push({ severity: 'info', code: 'PE_DOTNET', message: `.NET runtime ${dotnet.runtimeVersion}` })
  const directories = parsed.directories.map((directory) => ({ ...directory, name: PE_DIRECTORIES[directory.index] ?? `directory-${directory.index}`, present: directory.rva > 0 && directory.size > 0 }))
  const sizes = {
    code: platform.sizeOfCode,
    initializedData: platform.sizeOfInitializedData,
    uninitializedData: platform.sizeOfUninitializedData,
    image: parsed.image_size,
    headers: parsed.header_size,
    file: b.length,
    overlay: parsed.overlay.size,
  }
  return { ...parsed, counts: { ...parsed.counts, modules: modules.length, delayImports: delayImports.count }, platform, checksum, security, sizes, modules, delayImports, relocations, dotnet, toolchain, anomalies, directories }
}

const ELF_OSABI_NAMES = new Map([
  [0, 'System V'], [1, 'HP-UX'], [2, 'NetBSD'], [3, 'Linux'], [4, 'GNU Hurd'], [6, 'Solaris'],
  [7, 'AIX'], [8, 'IRIX'], [9, 'FreeBSD'], [10, 'Tru64'], [11, 'Modesto'], [12, 'OpenBSD'],
  [13, 'OpenVMS'], [14, 'NonStop Kernel'], [15, 'AROS'], [16, 'Fenix OS'], [17, 'CloudABI'],
  [64, 'ARM'], [97, 'ARM'], [255, 'Standalone'],
])
const ELF_DYNAMIC_TAGS = new Map([
  [1, 'needed'], [5, 'strtab'], [6, 'symtab'], [7, 'rela'], [8, 'relasz'], [9, 'relaent'],
  [12, 'init'], [13, 'fini'], [14, 'soname'], [15, 'rpath'], [20, 'pltrel'], [22, 'textrel'],
  [23, 'jmprel'], [24, 'bind-now'], [25, 'init-array'], [26, 'fini-array'], [29, 'runpath'],
  [30, 'flags'], [0x6ffffef5, 'gnu-hash'], [0x6ffffff0, 'versym'], [0x6ffffff9, 'relacount'],
  [0x6ffffffa, 'relcount'], [0x6ffffffb, 'flags-1'], [0x6ffffffc, 'verdef'], [0x6ffffffe, 'verneed'],
])
const MACHO_FLAGS = new Map([
  [0x1, 'noundefs'], [0x2, 'incrlink'], [0x4, 'dyldlink'], [0x8, 'bindatload'], [0x10, 'prebound'],
  [0x20, 'split-segs'], [0x40, 'lazy-init'], [0x80, 'twolevel'], [0x100, 'force-flat'],
  [0x200, 'nomultidefs'], [0x400, 'nofixprebinding'], [0x800, 'prebindable'], [0x1000, 'allmodsbnd'],
  [0x2000, 'subsections-via-symbols'], [0x4000, 'canonical'], [0x8000, 'weak-defines'],
  [0x10000, 'binds-to-weak'], [0x20000, 'allow-stack-execution'], [0x40000, 'root-safe'],
  [0x80000, 'setuid-safe'], [0x100000, 'no-reexported-dylibs'], [0x200000, 'pie'],
  [0x400000, 'dead-strippable-dylib'], [0x800000, 'has-tlv-descriptors'], [0x1000000, 'no-heap-execution'],
  [0x2000000, 'app-extension-safe'],
])
const MACHO_PLATFORMS = new Map([[1, 'macOS'], [2, 'iOS'], [3, 'tvOS'], [4, 'watchOS'], [5, 'bridgeOS'], [6, 'macCatalyst'], [7, 'iOS-simulator'], [8, 'tvOS-simulator'], [9, 'watchOS-simulator'], [10, 'driverKit']])

function formatSourceVersion(value) {
  const big = BigInt(value)
  return `${big >> 40n}.${(big >> 30n) & 0x3ffn}.${(big >> 20n) & 0x3ffn}.${(big >> 10n) & 0x3ffn}.${big & 0x3ffn}`
}

function enrichElf(b, parsed) {
  const little = parsed.endian === 'LE'
  const r = elfReader(b, little)
  const interp = parsed.segments.find((segment) => segment.type_id === 3)
  const stack = parsed.segments.find((segment) => segment.type_id === 0x6474e551)
  const dynamic = { tags: {}, needed: [], soname: parsed.soname, rpath: parsed.rpath, runpath: parsed.runpath, bindNow: false }
  const dynamicSection = parsed.sections.find((section) => section.type_id === 6)
  if (dynamicSection) {
    const strtab = parsed.sections[dynamicSection.link]
    const str = (offset) => strtab && strtab.offset + offset < b.length ? cstr(b, strtab.offset + offset, 512) : ''
    const entrySize = dynamicSection.entry_size || (parsed.bits === 64 ? 16 : 8)
    for (let offset = dynamicSection.offset; offset + entrySize <= Math.min(b.length, dynamicSection.offset + dynamicSection.size); offset += entrySize) {
      const tag = Number(parsed.bits === 64 ? r.u64(offset) : BigInt(r.u32(offset)))
      const value = Number(parsed.bits === 64 ? r.u64(offset + 8) : BigInt(r.u32(offset + 4)))
      if (tag === 0) break
      const name = ELF_DYNAMIC_TAGS.get(tag)
      if (name) dynamic.tags[name] = value
      if (tag === 1) dynamic.needed.push(str(value))
      else if (tag === 14) dynamic.soname = str(value)
      else if (tag === 15) dynamic.rpath = str(value)
      else if (tag === 29) dynamic.runpath = str(value)
    }
    dynamic.bindNow = dynamic.tags['bind-now'] === 1 || (dynamic.tags.flags & 0x8) !== 0 || (dynamic.tags['flags-1'] & 0x1) !== 0
  }
  const symbolCounts = {}
  for (const symbol of parsed.symbols) {
    const key = `${symbol.bind}/${symbol.type}`
    symbolCounts[key] = (symbolCounts[key] ?? 0) + 1
  }
  const hasSection = (name) => parsed.sections.some((section) => section.name === name)
  const debug = {
    hasSymtab: hasSection('.symtab'),
    hasDebugInfo: hasSection('.debug_info'),
    hasDebugLine: hasSection('.debug_line'),
    stripped: !hasSection('.symtab'),
  }
  const gccCommandLine = parsed.sections.find((section) => section.name === '.GCC.command.line')
  const toolchain = {
    compiler: parsed.build.comment || (debug.hasDebugInfo ? 'compiler emitting DWARF' : 'unknown'),
    gccCommandLine: gccCommandLine ? b.toString('utf8', gccCommandLine.offset, Math.min(b.length, gccCommandLine.offset + gccCommandLine.size)).replace(/\0/gu, ' ').trim() : '',
    lto: parsed.sections.some((section) => section.name.includes('lto')),
    buildId: parsed.build.build_id,
    debug,
  }
  const relocs = parsed.sections.filter((section) => section.type_id === 4 || section.type_id === 9)
  const relocations = { sections: relocs.length, entries: 0, byType: {} }
  for (const section of relocs) {
    const entrySize = section.entry_size || (section.type_id === 4 ? (parsed.bits === 64 ? 24 : 12) : (parsed.bits === 64 ? 16 : 8))
    const count = Math.floor(section.size / entrySize)
    relocations.entries += count
    for (let index = 0; index < Math.min(count, 20000); index += 1) {
      const at = section.offset + index * entrySize
      if (at + entrySize > b.length) break
      let type
      if (parsed.bits === 64) {
        const info = r.u64(at + (section.type_id === 4 ? 8 : 8))
        type = Number(info & 0xffffffffn)
      } else {
        const info = r.u32(at + (section.type_id === 4 ? 4 : 4))
        type = info & 0xff
      }
      relocations.byType[type] = (relocations.byType[type] ?? 0) + 1
    }
  }
  const versionMap = new Map()
  const verdef = parsed.sections.find((section) => section.name === '.gnu.version_d')
  if (verdef) {
    let offset = verdef.offset
    for (let index = 0; index < 128 && offset + 20 <= Math.min(b.length, verdef.offset + verdef.size); index += 1) {
      const indexValue = u16le(b, offset + 4)
      const aux = u32le(b, offset + 12)
      const next = u32le(b, offset + 16)
      if (aux === 0) break
      const name = cstr(b, verdef.offset + aux, 256)
      versionMap.set(indexValue & 0x7fff, name)
      if (next === 0) break
      offset = verdef.offset + next
    }
  }
  const verneed = parsed.sections.find((section) => section.name === '.gnu.version_r')
  if (verneed) {
    let offset = verneed.offset
    for (let index = 0; index < 128 && offset + 16 <= Math.min(b.length, verneed.offset + verneed.size); index += 1) {
      const count = u16le(b, offset + 2)
      const auxOffset = u32le(b, offset + 8)
      const next = u32le(b, offset + 12)
      let aux = auxOffset
      for (let entry = 0; entry < count; entry += 1) {
        const at = verneed.offset + aux
        if (at + 16 > b.length) break
        const other = u16le(b, at + 6)
        const name = cstr(b, verneed.offset + u32le(b, at + 8), 256)
        versionMap.set(other & 0x7fff, name)
        const auxNext = u32le(b, at + 12)
        if (auxNext === 0) break
        aux += auxNext
      }
      if (next === 0) break
      offset = verneed.offset + next
    }
  }
  const versym = parsed.sections.find((section) => section.name === '.gnu.version')
  if (versym) {
    const dynamicSymbols = parsed.symbols.filter((symbol) => symbol.source === 'dynsym')
    dynamicSymbols.forEach((symbol, index) => {
      const at = versym.offset + index * 2
      if (at + 2 > b.length) return
      const value = u16le(b, at)
      const name = versionMap.get(value & 0x7fff)
      if (name) symbol.version = name
    })
  }
  const anomalies = []
  for (const section of parsed.sections) {
    if ((section.flags & 0x1) !== 0 && (section.flags & 0x2) !== 0 && (section.flags & 0x4) !== 0) anomalies.push({ severity: 'warn', code: 'ELF_WRITABLE_EXECUTABLE_SECTION', message: `${section.name} is writable and executable` })
    if (section.offset + section.size > b.length) anomalies.push({ severity: 'error', code: 'ELF_SECTION_OUT_OF_FILE', message: `${section.name} extends past the file` })
  }
  for (const segment of parsed.segments) {
    if (segment.type_id === 1 && (segment.flags & 0x1) !== 0 && (segment.flags & 0x2) !== 0) anomalies.push({ severity: 'warn', code: 'ELF_WRITABLE_EXECUTABLE_SEGMENT', message: `PT_LOAD at ${hx(segment.vaddr)} is writable and executable` })
  }
  if (stack && (stack.flags & 0x1) !== 0) anomalies.push({ severity: 'warn', code: 'ELF_EXECUTABLE_STACK', message: 'PT_GNU_STACK is executable' })
  if (!parsed.segments.some((segment) => segment.type_id === 1)) anomalies.push({ severity: 'warn', code: 'ELF_NO_LOAD_SEGMENT', message: 'no PT_LOAD segment' })
  if (parsed.kind === 'executable' && !interp) anomalies.push({ severity: 'info', code: 'ELF_NO_INTERPRETER', message: 'executable has no PT_INTERP (static)' })
  if (debug.stripped) anomalies.push({ severity: 'info', code: 'ELF_STRIPPED', message: 'no .symtab (stripped)' })
  if (parsed.symbols.length === 0) anomalies.push({ severity: 'info', code: 'ELF_NO_SYMBOLS', message: 'no symbol tables parsed' })
  return {
    ...parsed,
    platform: {
      os: 'unix',
      osabi: ELF_OSABI_NAMES.get(parsed.osabi) ?? `osabi-${parsed.osabi}`,
      class: `ELF${parsed.bits}`,
      data: parsed.endian === 'LE' ? '2\'s complement little endian' : '2\'s complement big endian',
      interpreter: interp ? cstr(b, interp.offset, 512) : '',
      executableStack: stack ? (stack.flags & 0x1) !== 0 : false,
    },
    dynamic,
    relocations,
    symbolCounts,
    symbolVersions: parsed.symbols.filter((symbol) => symbol.version).length,
    toolchain,
    anomalies,
  }
}

function enrichMachO(b, parsed) {
  let little = parsed.endian === 'LE'
  const r = elfReader(b, little)
  let minOs = ''
  let sdk = ''
  let buildPlatform = ''
  let sourceVersion = 0n
  let dylinker = ''
  let codeSignature = { present: false, offset: 0, size: 0 }
  let encryption = { present: false, offset: 0, size: 0, id: 0 }
  let dyldInfo = null
  let cursor = parsed.header_size
  for (let index = 0; index < parsed.ncmds; index += 1) {
    if (cursor + 8 > b.length) break
    const command = r.u32(cursor)
    const size = r.u32(cursor + 4)
    if (size < 8 || cursor + size > b.length) break
    if (command === 0x24 || command === 0x25) {
      minOs = `${r.u32(cursor + 8) >>> 16}.${(r.u32(cursor + 8) >>> 8) & 0xff}.${r.u32(cursor + 8) & 0xff}`
      sdk = `${r.u32(cursor + 12) >>> 16}.${(r.u32(cursor + 12) >>> 8) & 0xff}.${r.u32(cursor + 12) & 0xff}`
    } else if (command === 0x32) {
      buildPlatform = MACHO_PLATFORMS.get(r.u32(cursor + 8)) ?? `platform-${r.u32(cursor + 8)}`
      minOs = `${r.u32(cursor + 12) >>> 16}.${(r.u32(cursor + 12) >>> 8) & 0xff}.${r.u32(cursor + 12) & 0xff}`
      sdk = `${r.u32(cursor + 16) >>> 16}.${(r.u32(cursor + 16) >>> 8) & 0xff}.${r.u32(cursor + 16) & 0xff}`
    } else if (command === 0x2a) {
      sourceVersion = r.u64(cursor + 8)
    } else if (command === 0x1d) {
      codeSignature = { present: true, offset: r.u32(cursor + 8), size: r.u32(cursor + 12) }
    } else if (command === 0x21 || command === 0x2c) {
      encryption = { present: r.u32(cursor + 16) !== 0, offset: r.u32(cursor + 8), size: r.u32(cursor + 12), id: r.u32(cursor + 16) }
    } else if (command === 0xe) {
      dylinker = cstr(b, cursor + r.u32(cursor + 8), 256)
    } else if (command === 0x22 || command === 0x80000022) {
      dyldInfo = { rebase: [r.u32(cursor + 8), r.u32(cursor + 12)], bind: [r.u32(cursor + 16), r.u32(cursor + 20)], weakBind: [r.u32(cursor + 24), r.u32(cursor + 28)], lazyBind: [r.u32(cursor + 32), r.u32(cursor + 36)], export: [r.u32(cursor + 40), r.u32(cursor + 44)] }
    }
    cursor += size
  }
  const anomalies = []
  if (!codeSignature.present) anomalies.push({ severity: 'info', code: 'MACHO_UNSIGNED', message: 'no LC_CODE_SIGNATURE' })
  if (encryption.present) anomalies.push({ severity: 'warn', code: 'MACHO_ENCRYPTED', message: 'LC_ENCRYPTION_INFO reports encrypted pages' })
  if (!parsed.build.uuid) anomalies.push({ severity: 'info', code: 'MACHO_NO_UUID', message: 'no LC_UUID' })
  if ((parsed.flags & 0x20000) !== 0) anomalies.push({ severity: 'warn', code: 'MACHO_ALLOW_STACK_EXECUTION', message: 'MH_ALLOW_STACK_EXECUTION is set' })
  if (parsed.entry === 0 && parsed.kind === 'executable') anomalies.push({ severity: 'info', code: 'MACHO_NO_ENTRY', message: 'no LC_MAIN/LC_UNIXTHREAD entry parsed' })
  return {
    ...parsed,
    platform: {
      os: buildPlatform || (parsed.family === 'macho-fat' ? 'universal' : 'darwin'),
      subtype: MACHO_CPU[parsed.machine] ?? `0x${parsed.machine.toString(16)}`,
      minOs,
      sdk,
      dylinker,
      flags: flagsFrom(parsed.flags, MACHO_FLAGS),
    },
    security: { signed: codeSignature.present, codeSignature, encrypted: encryption.present, encryption, pie: (parsed.flags & 0x200000) !== 0, allowStackExecution: (parsed.flags & 0x20000) !== 0 },
    toolchain: { uuid: parsed.build.uuid, sourceVersion: sourceVersion === 0n ? '' : formatSourceVersion(sourceVersion), minOs, sdk },
    dyldInfo,
    anomalies,
  }
}

function readSzOrOrd(b, end, state) {
  if (state.offset + 2 > end) return { value: '' }
  const at = state.offset
  const first = u16le(b, at)
  if (first === 0) { state.offset += 2; return { value: '' } }
  if (first === 0xffff) {
    const ordinal = u16le(b, at + 2)
    state.offset += 4
    return { value: `#${ordinal}`, ordinal }
  }
  let cursor = at
  while (cursor + 1 < end && !(b[cursor] === 0 && b[cursor + 1] === 0)) cursor += 2
  const value = b.toString('utf16le', at, cursor)
  state.offset = cursor + 2
  return { value }
}

function parseDialogResource(b, item) {
  const start = item.offset
  const end = Math.min(b.length, start + item.size)
  const extended = u16le(b, start) === 1 && u16le(b, start + 2) === 0xffff
  let at
  let style
  let exStyle
  let count
  let x
  let y
  let cx
  let cy
  if (extended) {
    exStyle = u32le(b, start + 8)
    style = u32le(b, start + 12)
    count = u16le(b, start + 16)
    x = b.readInt16LE(start + 18)
    y = b.readInt16LE(start + 20)
    cx = b.readInt16LE(start + 22)
    cy = b.readInt16LE(start + 24)
    at = start + 26
  } else {
    style = u32le(b, start)
    exStyle = u32le(b, start + 4)
    count = u16le(b, start + 8)
    x = b.readInt16LE(start + 10)
    y = b.readInt16LE(start + 12)
    cx = b.readInt16LE(start + 14)
    cy = b.readInt16LE(start + 16)
    at = start + 18
  }
  const state = { offset: at }
  const menu = readSzOrOrd(b, end, state)
  const windowClass = readSzOrOrd(b, end, state)
  const title = readSzOrOrd(b, end, state)
  let font = null
  if ((style & 0x40) !== 0 && state.offset + 2 <= end) {
    const pointSize = u16le(b, state.offset)
    state.offset += 2
    if (extended) {
      const weight = u16le(b, state.offset)
      const italic = b[state.offset + 2]
      const charset = b[state.offset + 3]
      state.offset += 4
      const typeface = readSzOrOrd(b, end, state)
      font = { pointSize, weight, italic: italic !== 0, charset, typeface: typeface.value }
    } else {
      const typeface = readSzOrOrd(b, end, state)
      font = { pointSize, typeface: typeface.value }
    }
  }
  state.offset = start + align4(state.offset - start)
  const items = []
  for (let index = 0; index < count; index += 1) {
    let itemStyle
    let itemExStyle
    let itemX
    let itemY
    let itemCx
    let itemCy
    let id
    if (extended) {
      if (state.offset + 24 > end) break
      itemExStyle = u32le(b, state.offset + 4)
      itemStyle = u32le(b, state.offset + 8)
      itemX = b.readInt16LE(state.offset + 12)
      itemY = b.readInt16LE(state.offset + 14)
      itemCx = b.readInt16LE(state.offset + 16)
      itemCy = b.readInt16LE(state.offset + 18)
      id = u32le(b, state.offset + 20)
      state.offset += 24
    } else {
      if (state.offset + 18 > end) break
      itemStyle = u32le(b, state.offset)
      itemExStyle = u32le(b, state.offset + 4)
      itemX = b.readInt16LE(state.offset + 8)
      itemY = b.readInt16LE(state.offset + 10)
      itemCx = b.readInt16LE(state.offset + 12)
      itemCy = b.readInt16LE(state.offset + 14)
      id = u16le(b, state.offset + 16)
      state.offset += 18
    }
    const itemClass = readSzOrOrd(b, end, state)
    const itemTitle = readSzOrOrd(b, end, state)
    const extraCount = state.offset + 2 <= end ? u16le(b, state.offset) : 0
    state.offset += 2 + extraCount
    state.offset = start + align4(state.offset - start)
    items.push({ id, style: itemStyle, exStyle: itemExStyle, x: itemX, y: itemY, cx: itemCx, cy: itemCy, class: itemClass.value, title: itemTitle.value })
  }
  return {
    format: 'json',
    value: { extended, style, exStyle, x, y, cx, cy, menu: menu.value, class: windowClass.value, title: title.value, font, items },
  }
}

function parseMenuResource(b, item, context = {}) {
  const start = item.offset
  const end = Math.min(b.length, start + item.size)
  const version = u16le(b, start)
  if (version === 1) {
    const offset = u16le(b, start + 2)
    const helpId = u32le(b, start + 4)
    let at = start + offset
    const items = []
    for (let index = 0; index < 512 && at + 12 <= end; index += 1) {
      const type = u32le(b, at)
      const state = u32le(b, at + 4)
      const id = u32le(b, at + 8)
      at += 12
      let cursor = at
      while (cursor + 1 < end && !(b[cursor] === 0 && b[cursor + 1] === 0)) cursor += 2
      const text = b.toString('utf16le', at, cursor)
      at = cursor + 2
      let itemHelp = 0
      if (at + 4 <= end) { itemHelp = u32le(b, at); at += 4 }
      items.push({ type, state, id, text, helpId: itemHelp, popup: (type & 0x80) !== 0 })
      if (type === 0 && state === 0 && id === 0 && text.length === 0) break
    }
    const value = { version, helpId, items }
    return { format: 'json', value: expandSubmenus(b, value, context) }
  }
  const offset = u16le(b, start + 2)
  let at = start + offset
  const items = []
  for (let index = 0; index < 512 && at + 4 <= end; index += 1) {
    const option = u16le(b, at)
    const id = u16le(b, at + 2)
    at += 4
    let cursor = at
    while (cursor + 1 < end && !(b[cursor] === 0 && b[cursor + 1] === 0)) cursor += 2
    const text = b.toString('utf16le', at, cursor)
    at = cursor + 2
    items.push({ option, id, text, popup: (option & 0x80) !== 0 })
    if (option === 0 && id === 0 && text.length === 0) break
  }
  const value = { version, items }
  return { format: 'json', value: expandSubmenus(b, value, context) }
}

function expandSubmenus(b, value, context) {
  const depth = context.depth ?? 0
  if (depth >= 3 || !Array.isArray(context.resources)) return value
  for (const entry of value.items) {
    if (!entry.popup) continue
    const child = context.resources.find((resource) => resource.type === 4 && Number(resource.nameValue) === Number(entry.id))
    if (child) {
      try {
        const decoded = decodePeResource(b, child, { ...context, depth: depth + 1 })
        if (decoded.format === 'json') entry.submenu = decoded.value
      } catch { /* leave the popup unresolved */ }
    }
  }
  return value
}

function parseAcceleratorResource(b, item) {
  const end = Math.min(b.length, item.offset + item.size)
  const entries = []
  for (let at = item.offset; at + 8 <= end && entries.length < 2048; at += 8) {
    const virt = b[at]
    const key = u16le(b, at + 2)
    const command = u16le(b, at + 4)
    if (virt === 0 && key === 0 && command === 0) break
    entries.push({
      virt,
      key,
      command,
      virtualKey: (virt & 0x01) !== 0,
      shift: (virt & 0x04) !== 0,
      control: (virt & 0x08) !== 0,
      alt: (virt & 0x10) !== 0,
    })
  }
  return { format: 'json', value: { entries } }
}

function parseStringTableResource(b, item) {
  const end = Math.min(b.length, item.offset + item.size)
  const base = Number(item.nameValue) * 16
  const strings = []
  let at = item.offset
  for (let index = 0; index < 16 && at + 2 <= end; index += 1) {
    const length = u16le(b, at)
    at += 2
    if (at + length * 2 > end) break
    if (length > 0) strings.push({ id: base + index, value: b.toString('utf16le', at, at + length * 2) })
    at += length * 2
  }
  return { format: 'json', value: { baseId: Number.isFinite(base) ? base : null, strings } }
}

function parseBitmapResource(b, item) {
  const payload = b.subarray(item.offset, Math.min(b.length, item.offset + item.size))
  if (payload.length < 40) return { format: 'base64', value: payload.toString('base64') }
  const header = u32le(payload, 0)
  if (header < 40) return { format: 'base64', value: payload.toString('base64') }
  return {
    format: 'json',
    value: {
      width: payload.readInt32LE(4),
      height: payload.readInt32LE(8),
      planes: u16le(payload, 12),
      bitCount: u16le(payload, 14),
      compression: u32le(payload, 16),
      sizeImage: u32le(payload, 20),
      pixels: payload.length - header,
    },
  }
}

function parseCursorGroupResource(b, item) {
  const payload = b.subarray(item.offset, Math.min(b.length, item.offset + item.size))
  if (payload.length < 6) return { format: 'base64', value: payload.toString('base64') }
  const count = u16le(payload, 4)
  const entries = []
  for (let index = 0; index < count; index += 1) {
    const at = 6 + index * 14
    if (at + 14 > payload.length) break
    entries.push({
      width: payload[at] || 256,
      height: payload[at + 1] || 256,
      colors: payload[at + 2],
      hotspotX: u16le(payload, at + 4),
      hotspotY: u16le(payload, at + 6),
      bytes: u32le(payload, at + 8),
      id: u16le(payload, at + 12),
    })
  }
  return { format: 'json', value: { count, entries } }
}

function looksTextual(buffer) {
  if (buffer.length === 0) return false
  let printable = 0
  for (let index = 0; index < buffer.length; index += 1) {
    const byte = buffer[index]
    if (byte === 9 || byte === 10 || byte === 13 || (byte >= 0x20 && byte <= 0x7e)) printable += 1
  }
  return printable / buffer.length > 0.85
}

export function decodePeResource(b, item, options = {}) {
  const includeBase64 = options.includeBase64 !== false
  const maxBytes = Math.max(1024, Math.min(262144, options.maxBytes ?? 65536))
  const payload = b.subarray(item.offset, Math.min(b.length, item.offset + item.size))
  const base = { type: item.type, typeName: item.typeName, name: item.name, language: item.language, size: item.size }
  const base64Result = () => {
    const truncated = payload.length > maxBytes
    return { ...base, format: 'base64', bytes: payload.length, truncated, base64: includeBase64 ? payload.subarray(0, maxBytes).toString('base64') : '', available: true }
  }
  try {
    if (item.type === 5) return { ...base, ...parseDialogResource(b, item) }
    if (item.type === 4) return { ...base, ...parseMenuResource(b, item, options) }
    if (item.type === 9) return { ...base, ...parseAcceleratorResource(b, item) }
    if (item.type === 6) return { ...base, ...parseStringTableResource(b, item) }
    if (item.type === 2) return { ...base, ...parseBitmapResource(b, item) }
    if (item.type === 12) return { ...base, ...parseCursorGroupResource(b, item) }
    if (item.type === 14) return { ...base, format: 'json', value: { note: 'see resources.icons for the synthesised ICO' } }
    if (item.type === 16) return { ...base, format: 'json', value: { note: 'see resources.version' } }
    if (item.type === 24) return { ...base, format: 'json', value: { note: 'see resources.manifest' } }
    if (looksTextual(payload)) return { ...base, format: 'text', text: payload.toString('utf8') }
    return base64Result()
  } catch (error) {
    return { ...base, format: 'error', error: error instanceof Error ? error.message : String(error) }
  }
}

function parseCoff(b) {
  const machine = u16le(b, 0)
  const sectionCount = u16le(b, 2)
  const timestamp = u32le(b, 4)
  const symbolPointer = u32le(b, 8)
  const symbolCount = u32le(b, 12)
  const optionalSize = u16le(b, 16)
  const characteristics = u16le(b, 18)
  const table = 20 + optionalSize
  const stringTable = symbolPointer + symbolCount * 18
  const sections = []
  for (let index = 0; index < sectionCount; index += 1) {
    const at = table + index * 40
    if (at + 40 > b.length) break
    let name = b.toString('ascii', at, at + 8).replace(/\0+$/u, '')
    if (name.startsWith('/') && /^\/\d+$/u.test(name)) {
      const offset = Number(name.slice(1))
      name = stringTable + offset < b.length ? cstr(b, stringTable + offset, 256) : name
    }
    const virtualSize = u32le(b, at + 8)
    const virtualAddress = u32le(b, at + 12)
    const rawSize = u32le(b, at + 16)
    const rawPointer = u32le(b, at + 20)
    const flags = u32le(b, at + 36)
    sections.push({
      index,
      name,
      type: 'section',
      flags,
      flags_text: peSectionFlags(flags),
      addr: virtualAddress,
      offset: rawPointer,
      size: rawSize,
      virtual_size: virtualSize,
      entropy: rawSize > 0 ? entropy(b, rawPointer, Math.min(rawSize, b.length - rawPointer)) : 0,
    })
  }
  const symbols = []
  if (symbolPointer > 0 && symbolCount > 0 && symbolPointer + symbolCount * 18 <= b.length) {
    let index = 0
    while (index < symbolCount) {
      const at = symbolPointer + index * 18
      const nameField = b.toString('ascii', at, at + 8)
      let name = nameField.replace(/\0+$/u, '').trim()
      if (name.startsWith('/')) {
        const offset = Number(name.slice(1))
        name = stringTable + offset < b.length ? cstr(b, stringTable + offset, 256) : name
      }
      const value = u32le(b, at + 8)
      const section = b.readInt16LE(at + 12)
      const type = u16le(b, at + 14)
      const storageClass = b[at + 16]
      const auxiliary = b[at + 17]
      symbols.push({ name, value, section, type, storageClass, auxiliary })
      index += 1 + auxiliary
    }
  }
  return {
    format: 'COFF', family: 'coff', bits: machine === 0x014c ? 32 : 64, endian: 'LE', kind: 'object',
    machine, machine_name: PE_MACHINE[machine] ?? `0x${machine.toString(16)}`,
    entry: 0, entry_rva: 0, image_base: 0, image_size: 0, header_size: 20,
    timestamp, timestamp_iso: timestamp > 0 ? new Date(timestamp * 1000).toISOString() : '',
    characteristics, sections, imports: [], exports: [], deps: [], symbols,
    build: { build_id: '', comment: '', pdb: '', uuid: '' },
    directories: [], resources: { present: false, typeCount: 0, entries: 0, items: [], list: [] },
    signature: { present: false, offset: 0, size: 0 }, overlay: { offset: 0, size: 0 },
    counts: { sections: sections.length, imports: 0, exports: 0, deps: 0, symbols: symbols.length, modules: 0 },
    anomalies: [],
  }
}

function parseArchive(b) {
  const members = []
  let offset = 8
  let longNames = Buffer.alloc(0)
  while (offset + 60 <= b.length) {
    const header = b.subarray(offset, offset + 60)
    if (header.toString('ascii', 58, 60) !== '`\n') break
    const rawName = header.toString('ascii', 0, 16).replace(/\s+$/u, '')
    const size = Number.parseInt(header.toString('ascii', 48, 58).trim(), 10)
    if (!Number.isFinite(size) || size < 0) break
    const start = offset + 60
    if (start + size > b.length) break
    if (rawName === '//') {
      longNames = b.subarray(start, start + size)
    } else if (rawName !== '/' && rawName !== '/SYM64/') {
      let name = rawName
      if (/^\/\d+$/u.test(rawName)) name = cstr(longNames, Number(rawName.slice(1)), 256)
      const member = { name, size, offset: start }
      if (size >= 20) {
        const detected = detect(b.subarray(start, Math.min(b.length, start + 20)))
        member.format = detected?.format ?? 'unknown'
      }
      members.push(member)
    }
    offset = start + size
    if (size % 2 === 1) offset += 1
  }
  return {
    format: 'Archive', family: 'archive', bits: 0, endian: 'LE', kind: 'archive',
    machine: 0, machine_name: 'archive', entry: 0, entry_rva: 0, image_base: 0, image_size: 0, header_size: 8,
    sections: [], imports: [], exports: [], deps: [], symbols: [], build: { build_id: '', comment: '', pdb: '', uuid: '' },
    directories: [], resources: { present: false, typeCount: 0, entries: 0, items: [], list: [] },
    signature: { present: false, offset: 0, size: 0 }, overlay: { offset: 0, size: 0 },
    members, counts: { sections: 0, imports: 0, exports: 0, deps: 0, symbols: 0, modules: 0, members: members.length, objects: members.filter((member) => member.format === 'COFF').length },
    anomalies: [],
  }
}

function derRead(b, offset) {
  if (offset + 2 > b.length) return null
  const tag = b[offset]
  let cursor = offset + 1
  let length = b[cursor]
  cursor += 1
  if ((length & 0x80) !== 0) {
    const count = length & 0x7f
    if (count === 0 || count > 4 || cursor + count > b.length) return null
    length = 0
    for (let index = 0; index < count; index += 1) length = length * 256 + b[cursor + index]
    cursor += count
  }
  if (cursor + length > b.length) return null
  return { tag, start: offset, header: cursor - offset, length, end: cursor + length }
}

function derChildren(b, node) {
  const children = []
  let offset = node.start + node.header
  while (offset < node.end) {
    const child = derRead(b, offset)
    if (!child) break
    children.push(child)
    offset = child.end
  }
  return children
}

function decodeOid(b, node) {
  if (node.length === 0) return ''
  const start = node.start + node.header
  const parts = [Math.floor(b[start] / 40), b[start] % 40]
  let value = 0
  for (let offset = start + 1; offset < node.end; offset += 1) {
    value = (value * 128) + (b[offset] & 0x7f)
    if ((b[offset] & 0x80) === 0) { parts.push(value); value = 0 }
  }
  return parts.join('.')
}

function decodeAsn1String(b, node) {
  const start = node.start + node.header
  if (node.tag === 0x1e) {
    let value = ''
    for (let offset = start; offset + 1 < node.end; offset += 2) value += String.fromCharCode(b.readUInt16BE(offset))
    return value
  }
  return b.toString('utf8', start, node.end)
}

function parseDerName(b, node) {
  const values = {}
  const labels = new Map([['2.5.4.3', 'CN'], ['2.5.4.11', 'OU'], ['2.5.4.10', 'O'], ['2.5.4.6', 'C'], ['2.5.4.8', 'ST'], ['2.5.4.7', 'L']])
  for (const set of derChildren(b, node)) {
    for (const sequence of derChildren(b, set)) {
      const parts = derChildren(b, sequence)
      if (parts.length < 2 || parts[0].tag !== 0x06) continue
      const label = labels.get(decodeOid(b, parts[0])) ?? decodeOid(b, parts[0])
      values[label] = decodeAsn1String(b, parts[1])
    }
  }
  return values
}

function parseDerTime(b, node) {
  const text = b.toString('ascii', node.start + node.header, node.end)
  if (node.tag === 0x17) {
    const year = Number(text.slice(0, 2))
    const full = 2000 + year
    return `${full}-${text.slice(2, 4)}-${text.slice(4, 6)}T${text.slice(6, 8)}:${text.slice(8, 10)}:${text.slice(10, 12)}Z`
  }
  return `${text.slice(0, 4)}-${text.slice(4, 6)}-${text.slice(6, 8)}T${text.slice(8, 10)}:${text.slice(10, 12)}:${text.slice(12, 14)}Z`
}

function parseDerCertificate(b, node) {
  const children = derChildren(b, node)
  if (children.length < 3) return null
  const tbs = children[0]
  const fields = derChildren(b, tbs)
  let index = 0
  if (fields[index]?.tag === 0xa0) index += 1
  const serial = fields[index]?.tag === 0x02 ? b.toString('hex', fields[index].start + fields[index].header, fields[index].end).toUpperCase() : ''
  index += 1
  const issuerNode = fields[index + 1]
  const validity = fields[index + 2]
  const subjectNode = fields[index + 3]
  const validityChildren = validity ? derChildren(b, validity) : []
  return {
    serial,
    issuer: issuerNode ? parseDerName(b, issuerNode) : {},
    subject: subjectNode ? parseDerName(b, subjectNode) : {},
    notBefore: validityChildren[0] ? parseDerTime(b, validityChildren[0]) : '',
    notAfter: validityChildren[1] ? parseDerTime(b, validityChildren[1]) : '',
    signatureAlgorithm: children[1]?.tag === 0x30 ? decodeOid(b, derChildren(b, children[1])[0] ?? { start: 0, header: 0, length: 0, end: 0, tag: 0 }) : '',
  }
}

function parsePkcs7(b) {
  const root = derRead(b, 0)
  if (!root || root.tag !== 0x30) return { certificates: [], signerCount: 0 }
  const content = derChildren(b, root)
  const signedWrapper = content[1]
  if (!signedWrapper) return { certificates: [], signerCount: 0 }
  const signed = derChildren(b, signedWrapper)[0]
  if (!signed || signed.tag !== 0x30) return { certificates: [], signerCount: 0 }
  const fields = derChildren(b, signed)
  const certificates = []
  let signerCount = 0
  for (const field of fields) {
    if (field.tag === 0xa0) {
      for (const certificate of derChildren(b, field)) {
        if (certificate.tag !== 0x30) continue
        const parsed = parseDerCertificate(b, certificate)
        if (parsed) certificates.push(parsed)
      }
    } else if (field.tag === 0x31) {
      signerCount = derChildren(b, field).length
    }
  }
  return { certificates, signerCount }
}

function parseAuthenticode(b, signature) {
  if (!signature?.present || signature.size < 8 || signature.offset + 8 > b.length) return { present: false, certificates: [], signerCount: 0 }
  const length = u32le(b, signature.offset)
  const revision = u16le(b, signature.offset + 4)
  const certificateType = u16le(b, signature.offset + 6)
  const bytes = b.subarray(signature.offset + 8, Math.min(b.length, signature.offset + Math.min(length, signature.size)))
  try {
    const parsed = parsePkcs7(bytes)
    return { present: true, revision, certificateType, bytes: bytes.length, ...parsed }
  } catch (error) {
    return { present: true, revision, certificateType, bytes: bytes.length, certificates: [], signerCount: 0, error: error instanceof Error ? error.message : String(error) }
  }
}

export function parseBuffer(b) {
  const found = detect(b)
  if (!found) throw new Error('unrecognized executable format')
  if (found.family === 'archive') return parseArchive(b)
  if (found.family === 'coff') return parseCoff(b)
  if (found.family === 'pe') return enrichPe(b, parsePe(b))
  if (found.family === 'elf') return enrichElf(b, parseElf(b))
  if (found.family === 'macho') return enrichMachO(b, parseMachO(b))
  const fat = parseFatMachO(b)
  return { ...fat, platform: { os: 'universal', subtype: 'universal', minOs: fat.platform?.minOs ?? '', sdk: fat.platform?.sdk ?? '' }, anomalies: [{ severity: 'info', code: 'MACHO_FAT', message: `${fat.architectures.length} architecture slice(s)` }] }
}

function elfSectionType(value) {
  return ({
    0: 'null', 1: 'progbits', 2: 'symtab', 3: 'strtab', 4: 'rela', 5: 'hash', 6: 'dynamic',
    7: 'note', 8: 'nobits', 9: 'rel', 10: 'shlib', 11: 'dynsym', 14: 'init-array', 15: 'fini-array',
    16: 'preinit-array', 17: 'group', 18: 'symtab-shndx',
  })[value] ?? `0x${value.toString(16)}`
}

function elfSectionFlags(flags) {
  const names = []
  if (flags & 0x1) names.push('write')
  if (flags & 0x2) names.push('alloc')
  if (flags & 0x4) names.push('exec')
  if (flags & 0x10) names.push('merge')
  if (flags & 0x20) names.push('strings')
  if (flags & 0x40) names.push('info-link')
  if (flags & 0x80) names.push('link-order')
  if (flags & 0x200) names.push('group')
  if (flags & 0x400) names.push('tls')
  if (flags & 0x800) names.push('compressed')
  return names.join(',')
}

function elfSegmentType(value) {
  return ({
    0: 'null', 1: 'load', 2: 'dynamic', 3: 'interp', 4: 'note', 5: 'shlib', 6: 'phdr', 7: 'tls',
    0x6474e550: 'gnu-eh-frame', 0x6474e551: 'gnu-stack', 0x6474e552: 'gnu-relro', 0x6474e553: 'gnu-property',
  })[value] ?? `0x${value.toString(16)}`
}

function elfSymbolBind(value) { return ({ 0: 'local', 1: 'global', 2: 'weak', 10: 'unique' })[value] ?? String(value) }
function elfSymbolType(value) { return ({ 0: 'notype', 1: 'object', 2: 'function', 3: 'section', 4: 'file', 5: 'common', 6: 'tls', 10: 'gnu-ifunc' })[value] ?? String(value) }
function elfVisibility(value) { return ({ 0: 'default', 1: 'internal', 2: 'hidden', 3: 'protected' })[value] ?? String(value) }

export function extractStrings(b, options = {}) {
  const minLength = Math.max(3, Math.min(64, options.minLength ?? 4))
  const limit = Math.max(1, Math.min(20000, options.limit ?? 2000))
  const items = []
  let asciiStart = -1
  const pushAscii = (start, end) => {
    if (end - start >= minLength && items.length < limit) items.push({ offset: start, text: b.toString('ascii', start, end), encoding: 'ascii' })
  }
  for (let i = 0; i < b.length; i += 1) {
    const byte = b[i]
    const printable = byte >= TEXT_CHARS && byte <= 0x7e
    if (printable) {
      if (asciiStart < 0) asciiStart = i
    } else if (asciiStart >= 0) {
      pushAscii(asciiStart, i)
      asciiStart = -1
      if (items.length >= limit) break
    }
  }
  if (asciiStart >= 0) pushAscii(asciiStart, b.length)
  if (items.length < limit) {
    for (let i = 0; i + 1 < b.length && items.length < limit; i += 1) {
      if (b[i] >= TEXT_CHARS && b[i] <= 0x7e && b[i + 1] === 0) {
        let end = i + 2
        while (end + 1 < b.length && b[end] >= TEXT_CHARS && b[end] <= 0x7e && b[end + 1] === 0) end += 2
        if ((end - i) / 2 >= minLength) {
          let text = ''
          for (let at = i; at < end; at += 2) text += String.fromCharCode(b[at])
          items.push({ offset: i, text, encoding: 'utf16le' })
        }
        i = Math.max(i, end - 2)
      }
    }
  }
  return items
}

export function hexdump(b, offset = 0, length = 256) {
  const start = Math.max(0, Math.min(b.length, offset))
  const end = Math.max(start, Math.min(b.length, start + Math.max(1, Math.min(65536, length))))
  const lines = []
  for (let at = start; at < end; at += 16) {
    const bytes = b.subarray(at, Math.min(end, at + 16))
    const hex = [...bytes].map((byte) => byte.toString(16).padStart(2, '0')).join(' ').padEnd(47, ' ')
    let text = ''
    for (const byte of bytes) text += byte >= TEXT_CHARS && byte <= 0x7e ? String.fromCharCode(byte) : '.'
    lines.push({ offset: at, hex, ascii: text })
  }
  return { offset: start, length: end - start, total: b.length, lines }
}
