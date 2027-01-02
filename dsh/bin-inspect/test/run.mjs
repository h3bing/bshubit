import path from 'node:path'
import { existsSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const directory = path.dirname(fileURLToPath(import.meta.url))
const fullSuites = ['parser.test.mjs', 'host.test.mjs', 'render.test.mjs']
const hasRepositoryFixtures = fullSuites.every((test) => existsSync(path.join(directory, test)))
  && existsSync(path.join(directory, 'fixtures', 'pe', 'pe64.exe'))
  && existsSync(path.join(directory, 'fixtures', 'resources', 'AddInUtil.exe'))
const tests = hasRepositoryFixtures
  ? ['parser.test.mjs', 'host.test.mjs', 'render.test.mjs', 'client.test.mjs']
  : ['package.test.mjs', 'client.test.mjs']
if (!hasRepositoryFixtures) console.log('NOTE: repository-only fixture suites are not present; running published-package smoke tests')

let failed = 0
for (const test of tests) {
  const result = spawnSync(process.execPath, [path.join(directory, test)], { stdio: 'inherit', env: process.env })
  if (result.status !== 0) failed += 1
}
process.exit(failed === 0 ? 0 : 1)
