import { spawn } from 'node:child_process'

const MAX_RESPONSE_BYTES = 128 * 1024 * 1024

function errorMessageOf(value) {
  return value instanceof Error ? value.message : String(value ?? '')
}

/**
 * Call one docmcp tool over MCP JSON-RPC stdio. Uses async spawn so rendering
 * a large document does not block the DSH Host event loop.
 */
export function callDocMcp(exe, tool, args = {}, options = {}) {
  return new Promise((resolve, reject) => {
    const request = [
      JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize', params: {} }),
      JSON.stringify({ jsonrpc: '2.0', id: 2, method: 'tools/call', params: { name: tool, arguments: args } }),
    ].join('\n') + '\n'
    if (typeof exe !== 'string' || exe.trim().length === 0) {
      reject(new Error('docmcp engine is not available for this platform; configure docmcp or bshubitRoot'))
      return
    }
    let child
    try {
      child = spawn(exe, [], { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true })
    } catch (error) {
      reject(new Error(`docmcp failed to start: ${errorMessageOf(error)}`))
      return
    }
    const out = []
    const err = []
    let bytes = 0
    let timedOut = false
    let overflowed = false
    let settled = false
    const cleanup = () => {
      try { child.stdin.destroy() } catch { /* ignore */ }
      try { child.stdout.destroy() } catch { /* ignore */ }
      try { child.stderr.destroy() } catch { /* ignore */ }
    }
    const terminate = () => {
      try {
        if (process.platform === 'win32' && child.pid) spawn('taskkill', ['/PID', String(child.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' }).unref()
        child.kill('SIGKILL')
      } catch { /* already gone */ }
    }
    const finish = (error) => {
      if (settled) return
      settled = true
      clearTimeout(timer)
      cleanup()
      if (error) { reject(error); return }
      const stdout = Buffer.concat(out).toString('utf8')
      const stderr = Buffer.concat(err).toString('utf8')
      let response = null
      for (const line of stdout.split(/\r?\n/u)) {
        if (line.trim().length === 0) continue
        try {
          const message = JSON.parse(line)
          if (message.id === 2) response = message
        } catch { /* ignore non-JSON noise */ }
      }
      if (!response) {
        reject(new Error(`docmcp returned no tool response${stderr.trim() ? `: ${stderr.trim().slice(0, 300)}` : ''}`))
        return
      }
      if (response.error) { reject(new Error(response.error.message || JSON.stringify(response.error))); return }
      if (response.result?.isError) {
        const text = textContent(response.result) || 'docmcp returned an error'
        reject(new Error(text))
        return
      }
      resolve(response.result)
    }
    const timer = setTimeout(() => {
      timedOut = true
      terminate()
      finish(new Error(`docmcp timed out after ${Math.max(1000, options.timeoutMs ?? 120000)} ms`))
    }, Math.max(1000, options.timeoutMs ?? 120000))
    const append = (target) => (chunk) => {
      bytes += chunk.length
      if (bytes > MAX_RESPONSE_BYTES) {
        overflowed = true
        terminate()
        finish(new Error(`docmcp output exceeds ${MAX_RESPONSE_BYTES} bytes; lower the canvas width/height or use a more compressed image format`))
        return
      }
      if (target === 'out') out.push(chunk); else err.push(chunk)
    }
    child.stdout.on('data', append('out'))
    child.stderr.on('data', append('err'))
    child.on('error', (error) => finish(new Error(`docmcp failed: ${errorMessageOf(error)}`)))
    child.on('close', (code) => {
      if (timedOut || overflowed) return
      if (code !== 0) {
        finish(new Error(`docmcp exited with ${code}${err.length ? `: ${Buffer.concat(err).toString('utf8').trim().slice(0, 300)}` : ''}`))
        return
      }
      finish(null)
    })
    child.stdin.on('error', () => { /* handled through close/error */ })
    child.stdin.end(request, 'utf8')
  })
}

export function textContent(result) {
  return (result?.content ?? [])
    .filter((item) => item?.type === 'text')
    .map((item) => item.text)
    .join('\n')
}

export function imageContent(result) {
  const image = (result?.content ?? []).find((item) => item?.type === 'image' && typeof item.data === 'string')
  if (!image) return null
  return { data: Buffer.from(image.data, 'base64'), mimeType: image.mimeType ?? 'image/png' }
}

export function toolJson(result) {
  const text = textContent(result).trim()
  if (text.length === 0) throw new Error('docmcp returned an empty JSON response')
  try { return JSON.parse(text) } catch { throw new Error(`docmcp returned invalid JSON: ${text.slice(0, 200)}`) }
}
