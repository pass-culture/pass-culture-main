/**
 * Checks the size of the production build against the budgets of `bundle-budget.json`.
 *
 * Run `pnpm build` first, then `pnpm check:bundle-budget`.
 *
 * Measured, from the built `index.html` (what a user downloads before the app can start):
 * - the initial JavaScript (entry + preloaded chunks): raw and gzip sizes,
 * - the initial CSS: raw and gzip sizes.
 * And, for the whole build:
 * - the total size of the SVG files,
 * - the size of the largest file of `assets/`.
 *
 * Exits with 1 when a budget is exceeded. When the size is well below its budget,
 * a hint suggests lowering it so that gains are not lost.
 */

import { appendFileSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { gzipSync } from 'node:zlib'

const __dirname = dirname(fileURLToPath(import.meta.url))
const BUILD_DIR = join(__dirname, '../build')
const BUDGET_PATH = join(__dirname, '../bundle-budget.json')
const LOWER_BUDGET_HINT_RATIO = 0.8

const toKB = (bytes) => Math.round((bytes / 1024) * 10) / 10

const getInitialAssets = (extension) => {
  const html = readFileSync(join(BUILD_DIR, 'index.html'), 'utf8')
  const pattern = new RegExp(
    `(?:src|href)="/?(assets/[^"]+\\.${extension})"`,
    'g'
  )

  return [...new Set([...html.matchAll(pattern)].map((match) => match[1]))]
}

const measureInitialAssets = (extension) => {
  const files = getInitialAssets(extension)
  let bytes = 0
  let gzipBytes = 0

  for (const file of files) {
    const content = readFileSync(join(BUILD_DIR, file))
    bytes += content.length
    gzipBytes += gzipSync(content).length
  }

  return { count: files.length, kb: toKB(bytes), gzipKb: toKB(gzipBytes) }
}

const measureAssetsFolder = () => {
  const assetsDir = join(BUILD_DIR, 'assets')
  let svgBytes = 0
  let largest = { name: '-', bytes: 0 }

  for (const name of readdirSync(assetsDir)) {
    const { size } = statSync(join(assetsDir, name))

    if (name.endsWith('.svg')) {
      svgBytes += size
    }
    if (size > largest.bytes) {
      largest = { name, bytes: size }
    }
  }

  return {
    svgKb: toKB(svgBytes),
    largestKb: toKB(largest.bytes),
    largestName: largest.name,
  }
}

const main = () => {
  let budget
  try {
    budget = JSON.parse(readFileSync(BUDGET_PATH, 'utf8'))
    statSync(join(BUILD_DIR, 'index.html'))
  } catch {
    console.error(
      'error =>',
      `Cannot read ${BUDGET_PATH} or ${join(BUILD_DIR, 'index.html')}. Run \`pnpm build\` first.`
    )
    process.exit(1)
  }

  const js = measureInitialAssets('js')
  const css = measureInitialAssets('css')
  const assets = measureAssetsFolder()

  const checks = [
    ['Initial JS', js.kb, budget.initialJs.maxKb, `${js.count} files`],
    ['Initial JS (gzip)', js.gzipKb, budget.initialJs.maxGzipKb, ''],
    ['Initial CSS', css.kb, budget.initialCss.maxKb, `${css.count} files`],
    ['Initial CSS (gzip)', css.gzipKb, budget.initialCss.maxGzipKb, ''],
    ['All SVG files', assets.svgKb, budget.svgTotalKb, ''],
    [
      'Largest file',
      assets.largestKb,
      budget.largestAssetKb,
      assets.largestName,
    ],
  ].map(([label, actual, max, detail]) => ({ label, actual, max, detail }))

  const lines = [
    '| Metric | Size (KB) | Budget (KB) | Status |',
    '|---|---:|---:|---|',
    ...checks.map(({ label, actual, max, detail }) => {
      const status = actual > max ? '❌ over budget' : '✅'
      const name = detail ? `${label} (${detail})` : label
      return `| ${name} | ${actual} | ${max} | ${status} |`
    }),
  ]
  const table = lines.join('\n')

  console.info(table)
  if (process.env.GITHUB_STEP_SUMMARY) {
    appendFileSync(
      process.env.GITHUB_STEP_SUMMARY,
      `### Bundle size budget\n\n${table}\n`
    )
  }

  const overBudget = checks.filter(({ actual, max }) => actual > max)
  const wellBelow = checks.filter(
    ({ actual, max }) => actual < max * LOWER_BUDGET_HINT_RATIO
  )

  if (wellBelow.length > 0) {
    console.warn(
      `\nHint: ${wellBelow.map(({ label }) => label).join(', ')} is more than ${Math.round((1 - LOWER_BUDGET_HINT_RATIO) * 100)}% below its budget: lower it in bundle-budget.json to keep the gain.`
    )
  }

  if (overBudget.length > 0) {
    console.error(
      `\nerror => ${overBudget.map(({ label }) => label).join(', ')} over budget. ` +
        'Reduce the bundle (lazy-load, smaller assets), or raise the budget in bundle-budget.json if the increase is intended.'
    )
    process.exit(1)
  }
}

main()
