import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { parseBuffer, extractStrings, hexdump, detect, decodePeResource } from '../lib/formats.js'

const fixtures = fileURLToPath(new URL('./fixtures', import.meta.url))
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }
const load = (relative) => readFile(`${fixtures}/${relative}`)

const pe64 = parseBuffer(await load('pe/pe64.exe'))
check('PE64 header', pe64.format === 'PE' && pe64.bits === 64 && pe64.endian === 'LE' && pe64.kind === 'executable' && pe64.machine_name === 'x64')
check('PE64 entry', pe64.entry === 4541608 && pe64.entry_rva === 347304, `${pe64.entry}/${pe64.entry_rva}`)
check('PE64 sections', pe64.sections.length === 3 && pe64.sections[0].name === '.text' && pe64.sections[0].flags_text === 'code,mem-execute,mem-read')
check('PE64 imports/deps', pe64.imports.length === 94 && pe64.deps.join(',') === 'kernel32.dll,msvcrt.dll,user32.dll,libtcc.dll')
check('PE64 platform/checksum', pe64.platform?.linkerVersion === '6.0' && pe64.checksum?.ok === true)
check('PE64 modules', pe64.modules.some((module) => module.module === 'msvcrt.dll' && module.imports === 58))
check('PE64 anomalies', pe64.anomalies.some((item) => item.code === 'PE_UNSIGNED'))

const pe32 = parseBuffer(await load('pe/pe32.exe'))
check('PE32 header', pe32.bits === 32 && pe32.machine_name === 'x86' && pe32.kind === 'executable' && pe32.sections.length > 0, `${pe32.bits}/${pe32.machine_name}`)
check('PE32 imports', pe32.imports.length > 0)

const libtcc = parseBuffer(await load('pe/libtcc.dll'))
check('PE DLL', libtcc.kind === 'dll' && libtcc.sections.length === 9 && libtcc.imports.length === 98 && libtcc.exports.length === 34)
check('PE export', libtcc.exports.some((item) => item.name === 'tcc_new'))

const notepad = parseBuffer(await load('resources/notepad64.exe'))
check('PE pdb/resources', notepad.build.pdb === 'notepad.pdb' && notepad.resources.typeCount === 5)
check('PE version/manifest', /^\d+\.\d+\.\d+\.\d+$/u.test(notepad.resources.version?.fixed?.fileVersion ?? '') && notepad.resources.manifest?.requestedExecutionLevel === 'asInvoker')
check('PE version tables', Array.isArray(notepad.resources.version?.tables) && notepad.resources.version.tables.length >= 1)

const managed = parseBuffer(await load('resources/AddInUtil.exe'))
check('PE .NET', managed.dotnet?.present === true && managed.dotnet?.metadataVersion?.startsWith('v4') && managed.dotnet.streams.length > 0)
check('PE .NET table counts', managed.dotnet?.typeCount > 0 && managed.dotnet?.methodCount > 0 && managed.dotnet?.tableCounts?.TypeRef > 0, `${managed.dotnet?.typeCount}/${managed.dotnet?.methodCount}`)
check('PE authenticode', managed.security?.authenticode?.present === true && managed.security.authenticode.certificates.length >= 1 && (managed.security.authenticode.certificates[0]?.subject?.O ?? '').includes('Microsoft'))

const fsquirtBuffer = await load('resources/fsquirt.exe')
const fsquirt = parseBuffer(fsquirtBuffer)
const dialogItem = fsquirt.resources.items.find((item) => item.type === 5)
const dialog = decodePeResource(fsquirtBuffer, dialogItem)
check('PE dialog', dialog.format === 'json' && dialog.value.items.length > 0 && dialog.value.title !== undefined, `${dialog.value?.items?.length ?? 0} controls`)
const stringItem = fsquirt.resources.items.find((item) => item.type === 6)
const stringTable = decodePeResource(fsquirtBuffer, stringItem)
check('PE string table', stringTable.format === 'json' && stringTable.value.strings.length > 0)

const appverifBuffer = await load('resources/appverifUI.dll')
const appverif = parseBuffer(appverifBuffer)
const menu = decodePeResource(appverifBuffer, appverif.resources.items.find((item) => item.type === 4))
check('PE menu', menu.format === 'json' && menu.value.items.length > 0, `${menu.value?.items?.length ?? 0} items`)

const iconBuffer = await load('resources/cliconfg.exe')
const iconParsed = parseBuffer(iconBuffer)
const iconItem = iconParsed.resources.items.find((item) => item.type === 3)
const icon = decodePeResource(iconBuffer, iconItem, { includeBase64: true, maxBytes: 4096 })
check('PE icon base64', icon.format === 'base64' && icon.base64.length > 0)

const accelerator = Buffer.alloc(16)
accelerator[0] = 0x11
accelerator.writeUInt16LE(0x41, 2)
accelerator.writeUInt16LE(100, 4)
const acceleratorItem = decodePeResource(accelerator, { type: 9, typeName: 'accelerator', name: '#1', language: 0, offset: 0, size: 16 })
check('PE accelerator', acceleratorItem.format === 'json' && acceleratorItem.value.entries[0].command === 100)

const elf = parseBuffer(await load('synthetic/elf64.elf'))
check('ELF64', elf.format === 'ELF' && elf.bits === 64 && elf.endian === 'LE' && elf.kind === 'executable' && elf.machine_name === 'x86-64')
check('ELF64 dynamic/toolchain', elf.deps[0] === 'libfoo.so' && elf.dynamic?.runpath === '/opt/lib' && elf.build.build_id === 'efbeadde' && elf.build.comment === 'GCC: test')
check('ELF64 anomalies', elf.anomalies.some((item) => item.code === 'ELF_STRIPPED'))
check('ELF64 symbol versions field', typeof elf.symbolVersions === 'number')
const be = parseBuffer(await load('synthetic/elf32be.elf'))
check('ELF32 BE', be.bits === 32 && be.endian === 'BE' && be.machine_name === 'x86')

const macho = parseBuffer(await load('synthetic/macho64.bin'))
check('Mach-O', macho.format === 'Mach-O' && macho.bits === 64 && macho.sections.length === 2 && macho.deps.join(',') === 'libfoo.dylib,libbar.dylib')
check('Mach-O platform', macho.platform?.flags.includes('pie') && /^[0-9a-f-]{36}$/u.test(macho.build.uuid))
const fat = parseBuffer(await load('synthetic/fatmacho.bin'))
check('Mach-O fat', fat.format === 'Mach-O fat' && fat.architectures.length === 1)
check('Mach-O fat slice details', fat.architectures[0]?.details?.format === 'Mach-O' && fat.architectures[0]?.details?.bits === 64)

const coff = parseBuffer(await load('synthetic/coff.obj'))
check('COFF object', coff.format === 'COFF' && coff.bits === 64 && coff.sections[0]?.name === '.text' && coff.kind === 'object')
check('COFF symbols', coff.symbols.length === 1 && coff.symbols[0].name === '.data' && coff.symbols[0].storageClass === 2)
const archive = parseBuffer(await load('synthetic/archive.lib'))
check('Archive', archive.format === 'Archive' && archive.counts.members === 1 && archive.counts.objects === 1)

for (const [name, needle] of [['synthetic/truncated-mz.bin', 'PE signature'], ['synthetic/truncated-elf.bin', 'ELF header'], ['synthetic/text.txt', 'unrecognized']]) {
  let message = ''
  try { parseBuffer(await load(name)) } catch (error) { message = error.message }
  check(`${name} rejected`, message.includes(needle), message)
}
check('detect', detect(pe64BufferOrText()) === null)
function pe64BufferOrText() { return Buffer.from('hello') }

const strings = extractStrings(Buffer.from('abc\0hello world\0'), { minLength: 3, limit: 10 })
check('strings', strings.some((item) => item.text === 'hello world' && item.encoding === 'ascii'))
const dump = hexdump(Buffer.from([0x4d, 0x5a, 0, 0x41]), 0, 4)
check('hexdump', dump.lines.length === 1 && dump.lines[0].ascii === 'MZ.A')

const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
