import { createZip, parseZip, crc32 } from '../lib/zip.js'

const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }

check('CRC32 reference vector', crc32(Buffer.from('123456789')) === 0xcbf43926)
const files = [
  { name: 'hello.txt', data: Buffer.from('hello artifact\n'.repeat(20)), mtime: new Date('2026-01-02T00:00:00Z') },
  { name: '目录/空文件.txt', data: Buffer.alloc(0), mtime: new Date('2026-01-02T00:00:00Z') },
  { name: 'bin/data.bin', data: Buffer.from([0, 1, 2, 3, 255, 254]), mtime: new Date('2026-01-02T00:00:00Z') },
]
const zip = createZip(files)
check('ZIP signature', zip.subarray(0, 4).equals(Buffer.from([0x50, 0x4b, 0x03, 0x04])))
const parsed = parseZip(zip)
check('ZIP entries', parsed.total_entries === 3 && parsed.entries.map((e) => e.name).join(',') === 'bin/data.bin,hello.txt,目录/空文件.txt', parsed.entries.map((e) => e.name).join(','))
const hello = parsed.entries.find((e) => e.name === 'hello.txt')
check('ZIP metadata', hello?.size === 300 && hello?.method === 8 && hello?.crc32 === crc32(Buffer.from('hello artifact\n'.repeat(20))).toString(16).padStart(8, '0'))
const empty = parsed.entries.find((e) => e.name === '目录/空文件.txt')
check('ZIP empty file', empty?.size === 0 && empty?.method === 0)
let rejected = ''
try { createZip([{ name: '../escape.txt', data: Buffer.from('x') }]) } catch (error) { rejected = error.message }
check('ZIP unsafe name rejected', rejected.includes('unsafe'))
let bad = ''
try { parseZip(Buffer.from('not a zip')) } catch (error) { bad = error.message }
check('ZIP invalid input rejected', bad.includes('not found') || bad.includes('outside') || bad.includes('invalid'), bad)

const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
