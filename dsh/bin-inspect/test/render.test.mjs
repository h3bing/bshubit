import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { parseBuffer } from '../lib/formats.js'
import { renderSections, renderEntropy, renderImageResource, decodeImageResource } from '../lib/render.js'

const fixtures = fileURLToPath(new URL('./fixtures', import.meta.url))
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }
const pngSignature = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])

const buffer = await readFile(`${fixtures}/pe/pe64.exe`)
const parsed = parseBuffer(buffer)
const sections = renderSections(parsed)
check('sections PNG signature', sections.subarray(0, 8).equals(pngSignature))
check('sections PNG size', sections.readUInt32BE(16) === 960 && sections.readUInt32BE(20) === 420)
const entropy = renderEntropy(buffer, parsed)
check('entropy PNG', entropy.subarray(0, 8).equals(pngSignature) && entropy.readUInt32BE(16) === 960)

const icons = await readFile(`${fixtures}/resources/cliconfg.exe`)
const iconParsed = parseBuffer(icons)
const iconItems = iconParsed.resources.items.filter((item) => item.type === 3)
let iconPayload = null
let decoded = null
for (const item of iconItems) {
  const payload = icons.subarray(item.offset, item.offset + item.size)
  const candidate = decodeImageResource(payload, 'icon')
  if (candidate) { iconPayload = payload; decoded = candidate; break }
}
check('ICO DIB decoded', decoded !== null && decoded.width > 0 && decoded.height > 0, decoded ? `${decoded.width}x${decoded.height}` : 'null')
const iconPng = renderImageResource(iconPayload, 'icon', { size: 256 })
check('icon PNG', iconPng !== null && iconPng.subarray(0, 8).equals(pngSignature) && iconPng.readUInt32BE(16) === 256)

const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
