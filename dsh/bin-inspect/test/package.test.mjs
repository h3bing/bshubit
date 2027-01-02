import path from 'node:path'
import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { parseBuffer } from '../lib/formats.js'
import { __test } from '../index.js'

const packageRoot = fileURLToPath(new URL('..', import.meta.url))
const fixtures = fileURLToPath(new URL('./fixtures/synthetic', import.meta.url))
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }

const elf = parseBuffer(await readFile(path.join(fixtures, 'elf64.elf')))
check('smoke ELF64 parse', elf.format === 'ELF' && elf.bits === 64 && elf.endian === 'LE')
const coff = parseBuffer(await readFile(path.join(fixtures, 'coff.obj')))
check('smoke COFF parse', coff.format === 'COFF' && coff.bits === 64 && coff.symbols.length === 1 && coff.symbols[0]?.name === '.data')
const archive = parseBuffer(await readFile(path.join(fixtures, 'archive.lib')))
check('smoke archive parse', archive.format === 'Archive' && archive.counts.members === 1 && archive.counts.objects === 1)
const macho = parseBuffer(await readFile(path.join(fixtures, 'macho64.bin')))
check('smoke Mach-O parse', macho.format === 'Mach-O' && macho.bits === 64 && macho.sections.length > 0)

const runtime = __test.createRuntime({ projectRoot: packageRoot })
const scan = await runtime.scanOf({ root: 'test/fixtures/synthetic', include_unknown: false }, packageRoot)
check('smoke scan envelope', scan.ok === true && scan.count === 8 && scan.recognized === 8 && scan.unknown === 0 && scan.by_format['Mach-O fat×1']?.count === 1, Object.keys(scan.by_format).join(', '))
const scanFile = (name) => scan.files.find((file) => file.path === name)
check('smoke scan precision', scanFile('coff.obj')?.label === 'COFF64' && scanFile('elf64.elf')?.label === 'ELF64' && scanFile('truncated-elf.bin')?.status === 'truncated' && scanFile('truncated-mz.bin')?.label === 'PE [truncated]')

const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
