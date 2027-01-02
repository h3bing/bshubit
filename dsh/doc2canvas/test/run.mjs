import path from 'node:path'
import { existsSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const directory = path.dirname(fileURLToPath(import.meta.url))
const hasRepositoryFixtures = existsSync(path.join(directory, 'formats.test.mjs'))
  && existsSync(path.join(directory, 'host.test.mjs'))
  && existsSync(path.join(directory, 'fixtures', 'rich.docx'))
const tests = hasRepositoryFixtures
  ? ['formats.test.mjs', 'host.test.mjs', 'client.test.mjs']
  : ['package.test.mjs', 'client.test.mjs']
if (!hasRepositoryFixtures) console.log('NOTE: repository-only fixture suites are not present; running published-package smoke tests')

let failed = 0
for (const test of tests) {
  const result = spawnSync(process.execPath, [path.join(directory, test)], { stdio: 'inherit', env: process.env })
  if (result.status !== 0) failed += 1
}
process.exit(failed === 0 ? 0 : 1)
