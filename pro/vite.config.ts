import { fileURLToPath, URL } from 'node:url'
import { fontPreloads } from '@pass-culture/design-system/lib/global/font-preloads'
import react from '@vitejs/plugin-react'
import { visualizer } from 'rollup-plugin-visualizer'
import { defineConfig, loadEnv, type Plugin } from 'vite'
import { createHtmlPlugin } from 'vite-plugin-html'
import { configDefaults, coverageConfigDefaults } from 'vitest/config'
import type { VerboseReporter } from 'vitest/reporters'

const getOrigin = (url?: string) => {
  try {
    return url ? new URL(url).origin : undefined
  } catch {
    return undefined
  }
}

const getApiOrigin = (mode: string, url?: string) => {
  const origin = getOrigin(url)
  // Unit tests do not load an env file nor render index.html
  if (!origin && mode !== 'test') {
    throw new Error(`VITE_API_URL is missing or invalid for mode "${mode}"`)
  }
  return origin
}

export default defineConfig(({ mode }) => {
  const srcDir = fileURLToPath(new URL('./src', import.meta.url))
  const env = loadEnv(mode, srcDir, 'VITE_')

  return {
    root: './src',
    build: {
      outDir: '../build',
      sourcemap: process.env.BUILD_SOURCEMAP === 'true',
      reportCompressedSize: process.env.ANALYZE_BUNDLE === 'true',
      assetsInlineLimit: 0,
    },
    resolve: {
      alias: {
        styles: fileURLToPath(new URL('./src/styles', import.meta.url)),
      },
      tsconfigPaths: true,
    },
    plugins: [
      react(),
      createHtmlPlugin({
        minify: true,
        inject: {
          data: {
            mode,
            // Origins whose connections are opened early by `<link rel="preconnect">` in index.html
            apiOrigin: getApiOrigin(mode, env.VITE_API_URL),
            sentryOrigin: getOrigin(env.VITE_SENTRY_SERVER_URL),
          },
        },
      }),
      visualizer({ filename: 'bundleStats.html' }),
      htmlPlugin(),
    ],
    server: { port: 3001 },
    preview: { port: 3001 },
    test: {
      root: '.',
      globals: true,
      environment: 'jsdom',
      setupFiles: ['./src/vitest.polyfills.ts', './src/vitest.setup.ts'],
      reporters:
        process.env.GITHUB_ACTIONS === 'true'
          ? []
          : [
              'verbose',
              {
                onTestRunEnd: ((testModules) => {
                  // Reporter to print slowest tests
                  const tests = testModules
                    .flatMap((m) => [...m.children.allTests()])
                    .filter((t) => (t.diagnostic()?.duration ?? 0) >= 1000)
                  tests.sort(
                    (x, y) =>
                      (x.diagnostic()?.duration ?? 0) -
                      (y.diagnostic()?.duration ?? 0)
                  )
                  tests.reverse()
                  if (tests.length > 1) {
                    console.info('Slow tests')
                    console.info(
                      Object.fromEntries(
                        tests.map((t) => {
                          const date = new Date(t.diagnostic()?.duration ?? 0)
                          return [
                            `${t.module.moduleId} | ${t.fullName}`,
                            `${date.getMilliseconds()}ms`,
                          ]
                        })
                      )
                    )
                  }
                }) satisfies VerboseReporter['onTestRunEnd'],
              },
            ],
      mockReset: true,
      restoreMocks: true,
      cacheDir: '.vitest_cache',
      css: { modules: { classNameStrategy: 'non-scoped' } },
      coverage: {
        provider: 'istanbul',
        reportsDirectory: 'coverage',
        reporter: ['text', 'json'],
        exclude: [
          '**/__mocks__/*',
          '**/factories/*',
          '**/tests/*',
          '**/*.stories.tsx',
          'config/*',
          'e2e/*',
          'scripts/*',
          'src/apiClient/adage/*',
          'src/apiClient/adresse/*',
          'src/apiClient/v1/*',
          'src/apiClient/zod/**',
          'src/vitest.*.ts',
          'docs-build/**',
          'storybook-static/**',
          ...coverageConfigDefaults.exclude,
        ],
      },
      minThreads: 4,
      maxThreads: 6,
      testTimeout: 30000,
      exclude: ['**/*.stories.tsx', ...configDefaults.exclude],
      env: {
        TZ: 'UTC',
      },
    },
    css: {
      devSourcemap: true,
      preprocessorOptions: {
        scss: {
          // TODO (igabriele, 2026-03-31): Investigate if that's not useless now or comment it to explain what it does.
          api: 'modern',
        } as any,
      },
    },
  }
})

const htmlPlugin = (): Plugin => {
  //  Inject the design-system fonts files in the index.html preloads
  return {
    name: 'html-transform',
    transformIndexHtml: {
      //  Run after the bundle is generated, to know the hashed URLs of the font files
      order: 'post',
      handler(html, ctx) {
        //  No bundle in dev mode, so no font file URL to preload
        if (!ctx.bundle) {
          return html
        }
        const bundle = ctx.bundle
        //  Match the emitted asset by its original file name: a prefix match on the
        //  hashed file name would also match the italic variant of the font
        const getFontUrl = (fontFile: string) => {
          const asset = Object.values(bundle).find(
            (output) =>
              output.type === 'asset' && output.names.includes(fontFile)
          )
          if (!asset) {
            throw new Error(
              `Design system font file ${fontFile} was not found in the bundle`
            )
          }
          return `/${asset.fileName}`
        }
        //  Only look up the font files when the HTML has the placeholder (not e.g. Storybook's)
        return html.replace(
          /<!-- inject:preload-design-system-fonts --><!-- endinject -->/g,
          () => fontPreloads(getFontUrl)
        )
      },
    },
  }
}
