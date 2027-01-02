import { readFile, writeFile, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { parseBuffer } from '../lib/formats.js'
import { renderSections, renderEntropy, renderImageResource } from '../lib/render.js'

const fixtures = fileURLToPath(new URL('../test/fixtures', import.meta.url))
const output = fileURLToPath(new URL('./visuals', import.meta.url))
await mkdir(output, { recursive: true })
const pe = await readFile(`${fixtures}/pe/pe64.exe`)
const parsed = parseBuffer(pe)
await writeFile(`${output}/sections.png`, renderSections(parsed))
await writeFile(`${output}/entropy.png`, renderEntropy(pe, parsed))
const icons = await readFile(`${fixtures}/resources/cliconfg.exe`)
const iconParsed = parseBuffer(icons)
const items = iconParsed.resources.items.filter((item) => item.type === 3)
let iconPng = null
for (const item of items) {
  iconPng = renderImageResource(icons.subarray(item.offset, item.offset + item.size), 'icon', { size: 256 })
  if (iconPng) break
}
if (iconPng) await writeFile(`${output}/icon.png`, iconPng)
console.log('docs visuals written')
