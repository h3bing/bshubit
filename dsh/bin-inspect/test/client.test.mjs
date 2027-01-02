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
check('hx helper', plugin.__test.hx(255) === '0xff' && plugin.__test.hx(undefined) === '')

const reg = { tabs: [], bodies: [], shortcuts: [], opened: [], locale: null }
const childOf = (services) => ({ effect: (fn) => { fn() }, ...services })
const ctx = {
  effect: (fn) => { fn() },
  locale: {
    register(namespace, locales) { reg.locale = { namespace, locales }; return () => {} },
    bind() { return (key) => key },
  },
  sidebarRight: { openTab(kind) { reg.opened.push(kind); return () => {} } },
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
    if (names.includes('shortcuts')) services.shortcuts = { register(def) { reg.shortcuts.push(def); return () => {} } }
    cb(childOf(services))
  },
}
plugin.apply(ctx)
check('locale', reg.locale?.namespace === 'binInspect' && reg.locale.locales.zh.title === '二进制检查器（PE / ELF / Mach-O / COFF）')
check('tab', reg.tabs.length === 1 && reg.tabs[0].kind === 'bshubit.bin-inspect' && reg.tabs[0].id === '@bshubit/dsh-bin-inspect/viewer')
check('body slot', reg.lastKey === 'sidebar.right.pane.tab' && reg.bodies.length === 1 && reg.bodies[0].meta.key === '@bshubit/dsh-bin-inspect/viewer')
check('shortcut', reg.shortcuts.length === 1 && reg.shortcuts[0].id === 'bshubit.bin-inspect.open')
check('shortcut binding', reg.shortcuts[0].defaults['web:windows'].code === 'KeyB' && reg.shortcuts[0].defaults['web:windows'].modifiers.includes('primary'))

const tree = reg.bodies[0].component({})
const kids = Array.isArray(tree) ? (tree[2] || []) : (tree?.children?.[0] || [])
const classOf = (node) => (Array.isArray(node) ? node[1]?.className : node?.props?.className)
check('header', (Array.isArray(tree) ? tree[0] : tree?.type) === 'div' && kids.some((node) => classOf(node) === 'bi-head'))
const tabs = kids.find((node) => classOf(node) === 'bi-tabs')
const tabNodes = Array.isArray(tabs?.[2]) ? tabs[2].flat() : []
check('10 tabs', tabNodes.filter((node) => String(classOf(node) || '').split(' ')[0] === 'bi-tab').length === 10)
check('verify UI wiring', source.includes("post('verify'") && source.includes("t('verifySignature')") && source.includes("info?.security?.authenticode"))
check('public empty initial path', source.includes("const [target, setTarget] = useState('')") && source.includes('emptyHint'))
check('visual state reset and race guard', source.includes("setRenderImage('')") && source.includes('if (seq !== renderSeq.current) return') && source.includes("setRenderMode('sections')"))
check('keyboard and aria wiring', source.includes("role: 'tab'") && source.includes("'aria-selected': tab === name") && source.includes("'aria-label': t('path')") && source.includes("role: onRow ? 'button'"))

const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
