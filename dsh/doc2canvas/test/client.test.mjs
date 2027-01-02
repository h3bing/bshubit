import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const source = await readFile(fileURLToPath(new URL('../client.js', import.meta.url)), 'utf8')
let factory = null
new Function('window', source)({ __ModuleLoader__: { load(definition) { factory = definition.factory } } })
if (typeof factory !== 'function') throw new Error('client factory not registered')
const fakeRequire = (name) => {
  if (name !== 'react') throw new Error(`unexpected require ${name}`)
  return {
    createElement: (...args) => args,
    useCallback: (fn) => fn,
    useEffect: () => {},
    useMemo: (fn) => fn(),
    useRef: (value) => ({ current: value }),
    useState: (value) => [typeof value === 'function' ? value() : value, () => {}],
  }
}
const plugin = factory(fakeRequire)
const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }
check('plugin shape', plugin && Array.isArray(plugin.inject) && typeof plugin.apply === 'function')
check('fmtBytes helper', plugin.__test.fmtBytes(1024) === '1.0 KiB' && plugin.__test.fmtBytes(512) === '512 B')

const reg = { tabs: [], bodies: [], locale: null }
const childOf = (services) => ({ effect: (fn) => { fn() }, ...services })
const ctx = {
  effect: (fn) => { fn() },
  locale: {
    register(namespace, locales) { reg.locale = { namespace, locales }; return () => {} },
    bind() { return (key) => key },
  },
  slots: {
    inject(key, cb) { reg.lastKey = key; const result = cb(); return typeof result === 'function' ? result : () => {} },
    register(meta, component) {
      if (meta.name === 'sidebar.right.pane.tab') reg.bodies.push({ meta, component })
      return () => {}
    },
  },
  inject(names, cb) {
    const services = {}
    if (names.includes('sidebarRightTabs')) services.sidebarRightTabs = { register(def) { reg.tabs.push(def); return () => {} } }
    cb(childOf(services))
  },
}
plugin.apply(ctx)
check('locale', reg.locale?.namespace === 'doc2canvas' && reg.locale.locales.zh.title === 'Doc2Canvas（统一 IR → 图片 / PDF）')
check('tab', reg.tabs.length === 1 && reg.tabs[0].kind === 'bshubit.doc2canvas' && reg.tabs[0].id === '@bshubit/dsh-doc2canvas/viewer')
check('body slot', reg.lastKey === 'sidebar.right.pane.tab' && reg.bodies.length === 1 && reg.bodies[0].meta.key === '@bshubit/dsh-doc2canvas/viewer')
const tree = reg.bodies[0].component({})
const classOf = (node) => (Array.isArray(node) ? node[1]?.className : node?.props?.className)
check('render page', classOf(tree) === 'dc-page' && Array.isArray(tree[2]) && tree[2].length >= 3)
check('canvas preview and zoom', source.includes('dc-canvas') && source.includes("setZoom('fit')") && source.includes('dc-canvas-img'))
check('settings drive format options', source.includes("post('settings')") && source.includes('image_formats') && source.includes('imageFormatOptions') && !source.includes("['png', 'jpeg', 'gif', 'bmp', 'tiff', 'pnm']"))
check('advanced settings controls', ['font', 'margin', 'body_size', 'line_height', 'h1', 'h2', 'h3', 'code_size', 'code_line_height', 'heading_space_before', 'heading_space_after', 'paragraph_space', 'list_indent', 'quote_indent', 'text_color', 'page_bg', 'code_bg', 'quote_bar'].every((field) => source.includes(`'${field}'`)) && source.includes("type: 'color'") && source.includes("post('render'") && source.includes('rawNumber'))
check('accessible labels', source.includes("'aria-label': t('path')") && source.includes("role: 'alert'") && source.includes("'aria-label': t('imageFormat')"))

const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
