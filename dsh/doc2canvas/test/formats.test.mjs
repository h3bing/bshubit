import { normalizeSourceFormat, normalizeImageFormat, matchesImageMagic, imageDimensions, IMAGE_FORMATS } from '../lib/formats.js'
import { createSettings, intInRange, normalizeColor } from '../lib/settings.js'

const checks = []
function check(name, cond, extra = '') { checks.push(!!cond); console.log((cond ? 'PASS ' : 'FAIL ') + name + (extra ? ' — ' + extra : '')) }

check('source extension detection', normalizeSourceFormat('report.pdf') === 'pdf' && normalizeSourceFormat('spec.docx') === 'docx' && normalizeSourceFormat('a.xlsx') === 'xlsx' && normalizeSourceFormat('x.pptx') === 'pptx' && normalizeSourceFormat('readme.md') === 'markdown')
check('source override and alias', normalizeSourceFormat('blob.bin', 'md') === 'markdown' && normalizeSourceFormat('blob.bin', 'PDF') === 'pdf')
check('unknown source', normalizeSourceFormat('blob.bin') === '')
check('image format aliases', normalizeImageFormat('jpg').format === 'jpeg' && normalizeImageFormat('tif').format === 'tiff' && normalizeImageFormat('ppm').format === 'pnm')
check('image extensions', normalizeImageFormat('png').ext === '.png' && normalizeImageFormat('jpeg').ext === '.jpg' && normalizeImageFormat('tiff').ext === '.tiff')
check('default image format', normalizeImageFormat(undefined).format === 'png')
let rejected = ''
try { normalizeImageFormat('webp') } catch (error) { rejected = error.message }
check('unsupported image format rejected', rejected.includes('unsupported image format'), rejected)
check('image formats registered', [...IMAGE_FORMATS.keys()].join(',') === 'png,jpeg,gif,bmp,tiff,pnm')
const normalizedSettings = createSettings({ defaultImageFormat: 'jpg', width: 99999, maxWidth: 1024, margin: -5, textColor: '#abc', body_size: 24 })
check('settings normalization', normalizedSettings.defaults.imageFormat === 'jpeg' && normalizedSettings.defaults.width === 1024 && normalizedSettings.defaults.margin === 0 && normalizedSettings.defaults.body_size === 24 && normalizedSettings.defaults.text_color === '#AABBCC' && normalizedSettings.bounds.width.max === 1024)
check('color normalization', normalizeColor('#abc') === '#AABBCC' && normalizeColor('0x112233') === '#112233' && normalizeColor(0x445566) === '#445566')
let invalidColor = ''
try { normalizeColor('blue') } catch (error) { invalidColor = error.message }
check('invalid color rejected', invalidColor.includes('invalid color'), invalidColor)
let outOfRange = ''
try { intInRange(4097, 800, 64, 4096, 'width') } catch (error) { outOfRange = error.message }
check('int range enforced', outOfRange.includes('between 64 and 4096'), outOfRange)

const pngHeader = Buffer.alloc(24)
pngHeader.writeUInt32BE(0x89504e47, 0)
pngHeader.writeUInt32BE(640, 16)
pngHeader.writeUInt32BE(360, 20)
check('PNG magic/dimensions', matchesImageMagic(pngHeader, 'png') && imageDimensions(pngHeader, 'png').width === 640 && imageDimensions(pngHeader, 'png').height === 360)
const jpeg = Buffer.from([0xff, 0xd8, 0xff, 0xc0, 0x00, 0x11, 0x08, 0x00, 0x20, 0x00, 0x40, 0x03, 0x01, 0x11, 0x00])
check('JPEG magic/dimensions', matchesImageMagic(jpeg, 'jpeg') && imageDimensions(jpeg, 'jpeg').width === 64 && imageDimensions(jpeg, 'jpeg').height === 32)
const gif = Buffer.alloc(10)
gif.write('GIF89a', 0, 'latin1')
gif.writeUInt16LE(320, 6)
gif.writeUInt16LE(200, 8)
check('GIF magic/dimensions', matchesImageMagic(gif, 'gif') && imageDimensions(gif, 'gif').width === 320 && imageDimensions(gif, 'gif').height === 200)
const bmp = Buffer.alloc(26)
bmp.write('BM', 0, 'latin1')
bmp.writeInt32LE(800, 18)
bmp.writeInt32LE(-600, 22)
check('BMP magic/dimensions', matchesImageMagic(bmp, 'bmp') && imageDimensions(bmp, 'bmp').width === 800 && imageDimensions(bmp, 'bmp').height === 600)
const pnm = Buffer.from('P6\n# comment\n640 360\n255\n', 'latin1')
check('PNM magic/dimensions', matchesImageMagic(pnm, 'pnm') && imageDimensions(pnm, 'pnm').width === 640 && imageDimensions(pnm, 'pnm').height === 360)

const failed = checks.filter((ok) => !ok).length
console.log('SUMMARY', checks.length - failed, '/', checks.length, 'passed')
process.exit(failed === 0 ? 0 : 1)
