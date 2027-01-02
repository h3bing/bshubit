import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { normalizeImageFormat } from './formats.js'

const PLUGIN_ROOT = path.resolve(fileURLToPath(new URL('..', import.meta.url)))
export const BUNDLED_FONT = path.join(PLUGIN_ROOT, 'tools', 'resource', 'LXGWWenKai-Regular.ttf')

export const SETTING_BOUNDS = Object.freeze({
  width: { min: 64, max: 4096, default: 800 },
  height: { min: 64, max: 20000, default: 6000 },
  margin: { min: 0, max: 400, default: 32 },
  body_size: { min: 8, max: 96, default: 16 },
  line_height: { min: 80, max: 300, default: 160 },
  h1: { min: 8, max: 128, default: 32 },
  h2: { min: 8, max: 128, default: 24 },
  h3: { min: 8, max: 128, default: 20 },
  code_size: { min: 8, max: 96, default: 14 },
  code_line_height: { min: 80, max: 300, default: 150 },
  heading_space_before: { min: 0, max: 200, default: 18 },
  heading_space_after: { min: 0, max: 200, default: 10 },
  paragraph_space: { min: 0, max: 200, default: 12 },
  list_indent: { min: 0, max: 200, default: 24 },
  quote_indent: { min: 0, max: 200, default: 20 },
})

export const DEFAULT_COLORS = Object.freeze({
  text_color: '#1F2328',
  page_bg: '#FFFFFF',
  code_bg: '#F2F3F5',
  quote_bar: '#C9CDD4',
})

export const STYLE_ARG_KEYS = Object.freeze([
  'font', 'margin', 'body_size', 'line_height', 'h1', 'h2', 'h3', 'code_size', 'code_line_height',
  'heading_space_before', 'heading_space_after', 'paragraph_space', 'list_indent', 'quote_indent',
  'text_color', 'page_bg', 'code_bg', 'quote_bar',
])

function pick(config, ...keys) {
  for (const key of keys) {
    const value = config?.[key]
    if (value !== undefined && value !== null && value !== '') return value
  }
  return undefined
}

function clampInt(value, fallback, min, max) {
  if (value === undefined || value === null || value === '') return fallback
  const n = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(n)) return fallback
  return Math.max(min, Math.min(max, Math.trunc(n)))
}

export function normalizeColor(value, fallback = '#000000') {
  if (value === undefined || value === null || value === '') return fallback
  if (typeof value === 'number') {
    const n = Math.trunc(value)
    if (!Number.isFinite(n) || n < 0 || n > 0xffffff) throw new Error('color must be between 0 and 0xFFFFFF')
    return '#' + n.toString(16).padStart(6, '0').toUpperCase()
  }
  if (typeof value !== 'string') throw new Error('color must be a hex string like #RRGGBB or an integer 0xRRGGBB')
  const text = value.trim().replace(/^0x/iu, '#')
  if (/^#?[0-9a-fA-F]{3}$/u.test(text)) {
    const h = text.replace(/^#/u, '')
    return ('#' + h[0] + h[0] + h[1] + h[1] + h[2] + h[2]).toUpperCase()
  }
  if (/^#?[0-9a-fA-F]{6}$/u.test(text)) return ('#' + text.replace(/^#/u, '')).toUpperCase()
  throw new Error(`invalid color "${value}"; use #RRGGBB or an integer 0xRRGGBB`)
}

function colorOr(value, fallback) {
  try { return normalizeColor(value, fallback) } catch { return fallback }
}

export function colorToInt(value) {
  return Number.parseInt(String(value).replace(/^#/u, ''), 16)
}

export function intInRange(value, fallback, min, max, label) {
  if (value === undefined || value === null || value === '') return fallback
  const n = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(n)) throw new Error(`${label} must be a number`)
  const int = Math.trunc(n)
  if (int < min || int > max) throw new Error(`${label} must be between ${min} and ${max}`)
  return int
}

/**
 * Merge plugin config with documented defaults. The returned `defaults` and
 * `bounds` are exposed to the sidebar so the UI never duplicates host values.
 */
export function createSettings(config = {}) {
  const maxWidth = clampInt(pick(config, 'maxWidth', 'max_width'), SETTING_BOUNDS.width.max, SETTING_BOUNDS.width.min, SETTING_BOUNDS.width.max)
  const maxHeight = clampInt(pick(config, 'maxHeight', 'max_height'), SETTING_BOUNDS.height.max, SETTING_BOUNDS.height.min, SETTING_BOUNDS.height.max)
  const imageFormat = normalizeImageFormat(pick(config, 'imageFormat', 'defaultImageFormat', 'image_format', 'default_image_format')).format
  const configuredFont = pick(config, 'font')
  const font = typeof configuredFont === 'string' && configuredFont.trim().length > 0 ? configuredFont.trim() : BUNDLED_FONT

  const defaults = {
    imageFormat,
    width: clampInt(pick(config, 'width'), SETTING_BOUNDS.width.default, SETTING_BOUNDS.width.min, maxWidth),
    height: clampInt(pick(config, 'height'), SETTING_BOUNDS.height.default, SETTING_BOUNDS.height.min, maxHeight),
    font,
    margin: clampInt(pick(config, 'margin'), SETTING_BOUNDS.margin.default, SETTING_BOUNDS.margin.min, SETTING_BOUNDS.margin.max),
    body_size: clampInt(pick(config, 'bodySize', 'body_size'), SETTING_BOUNDS.body_size.default, SETTING_BOUNDS.body_size.min, SETTING_BOUNDS.body_size.max),
    line_height: clampInt(pick(config, 'lineHeight', 'line_height'), SETTING_BOUNDS.line_height.default, SETTING_BOUNDS.line_height.min, SETTING_BOUNDS.line_height.max),
    h1: clampInt(pick(config, 'h1'), SETTING_BOUNDS.h1.default, SETTING_BOUNDS.h1.min, SETTING_BOUNDS.h1.max),
    h2: clampInt(pick(config, 'h2'), SETTING_BOUNDS.h2.default, SETTING_BOUNDS.h2.min, SETTING_BOUNDS.h2.max),
    h3: clampInt(pick(config, 'h3'), SETTING_BOUNDS.h3.default, SETTING_BOUNDS.h3.min, SETTING_BOUNDS.h3.max),
    code_size: clampInt(pick(config, 'codeSize', 'code_size'), SETTING_BOUNDS.code_size.default, SETTING_BOUNDS.code_size.min, SETTING_BOUNDS.code_size.max),
    code_line_height: clampInt(pick(config, 'codeLineHeight', 'code_line_height'), SETTING_BOUNDS.code_line_height.default, SETTING_BOUNDS.code_line_height.min, SETTING_BOUNDS.code_line_height.max),
    heading_space_before: clampInt(pick(config, 'headingSpaceBefore', 'heading_space_before'), SETTING_BOUNDS.heading_space_before.default, SETTING_BOUNDS.heading_space_before.min, SETTING_BOUNDS.heading_space_before.max),
    heading_space_after: clampInt(pick(config, 'headingSpaceAfter', 'heading_space_after'), SETTING_BOUNDS.heading_space_after.default, SETTING_BOUNDS.heading_space_after.min, SETTING_BOUNDS.heading_space_after.max),
    paragraph_space: clampInt(pick(config, 'paragraphSpace', 'paragraph_space'), SETTING_BOUNDS.paragraph_space.default, SETTING_BOUNDS.paragraph_space.min, SETTING_BOUNDS.paragraph_space.max),
    list_indent: clampInt(pick(config, 'listIndent', 'list_indent'), SETTING_BOUNDS.list_indent.default, SETTING_BOUNDS.list_indent.min, SETTING_BOUNDS.list_indent.max),
    quote_indent: clampInt(pick(config, 'quoteIndent', 'quote_indent'), SETTING_BOUNDS.quote_indent.default, SETTING_BOUNDS.quote_indent.min, SETTING_BOUNDS.quote_indent.max),
    text_color: colorOr(pick(config, 'textColor', 'text_color'), DEFAULT_COLORS.text_color),
    page_bg: colorOr(pick(config, 'pageBg', 'page_bg'), DEFAULT_COLORS.page_bg),
    code_bg: colorOr(pick(config, 'codeBg', 'code_bg'), DEFAULT_COLORS.code_bg),
    quote_bar: colorOr(pick(config, 'quoteBar', 'quote_bar'), DEFAULT_COLORS.quote_bar),
  }

  const bounds = {}
  for (const [key, value] of Object.entries(SETTING_BOUNDS)) {
    bounds[key] = { min: value.min, max: key === 'width' ? maxWidth : key === 'height' ? maxHeight : value.max }
  }
  return { defaults, bounds }
}
