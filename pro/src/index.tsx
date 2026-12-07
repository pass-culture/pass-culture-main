import './styles/index.scss'

import orejimeStylesUrl from 'orejime/dist/orejime-standard.css?url'
import orejimeScriptUrl from 'orejime/dist/orejime-standard-fr.js?url'
import React from 'react'
import { createRoot } from 'react-dom/client'

import { initializeSentry } from '@/app/App/analytics/sentry'
import { SENTRY_SERVER_URL } from '@/commons/utils/config'

import { Root } from 'Root'
import { unregister } from './registerServiceWorker'

const isAdageIframe = window.location.href.includes('adage-iframe')

// Strip the cache-busting reload marker before any component can read it from the URL.
const urlBeforeMount = new URL(window.location.href)
if (urlBeforeMount.searchParams.has('_reload')) {
  urlBeforeMount.searchParams.delete('_reload')
  window.history.replaceState(
    null,
    '',
    `${urlBeforeMount.pathname}${urlBeforeMount.search}${urlBeforeMount.hash}`
  )
}

// Initialize Sentry
if (SENTRY_SERVER_URL) {
  initializeSentry()
}

// load and initialise hotjar library for all pc pro except adage-iframe
// included in the bundle instead of <script> tag in index.html
// to avoid the need of 'insafe-inline' in Content Security Policy
if (!isAdageIframe) {
  if (import.meta.env.MODE !== 'development') {
    // biome-ignore lint/suspicious/noExplicitAny: Hotjar script.
    ;((h: any, o, t, j, a?: any, r?: any, tmpl?: any) => {
      h.hj =
        h.hj ||
        (() => {
          // @ts-expect-error
          // biome-ignore lint: Dubious (`arguments` doesn't exist in arrow functions) but this an external library.
          ;(h.hj.q = h.hj.q || []).push(arguments)
        })
      h._hjSettings = {
        hjid: 2925982,
        hjsv: 6,
      }
      a = o.getElementsByTagName('head')[0]
      tmpl = o.createElement('template')
      tmpl.dataset.purpose = 'hotjar'
      r = o.createElement('script')
      r.async = 1
      r.src = t + h._hjSettings.hjid + j + h._hjSettings.hjsv
      tmpl.content.appendChild(r)
      a.appendChild(tmpl)
    })(
      globalThis,
      globalThis.document,
      'https://static.hotjar.com/c/hotjar-',
      '.js?sv='
    )
  }
  // We do the same thing for orejime scripts, served from our own origin
  const head = document.getElementsByTagName('head')[0]
  const script = document.createElement('script')
  script.src = orejimeScriptUrl
  script.addEventListener('load', () => {
    globalThis.dispatchEvent(new Event('orejime-script-loaded'))
  })
  head.appendChild(script)
  const link = document.createElement('link')
  link.rel = 'stylesheet'
  link.href = orejimeStylesUrl
  head.appendChild(link)
}

// Start app
// @ts-expect-error
const root = createRoot(document.getElementById('root'))

root.render(
  <React.StrictMode>
    <Root isAdageIframe={isAdageIframe} />
  </React.StrictMode>
)

// If you want your app to work offline and load faster, you can change
// unregister() to register() below. Note this comes with some pitfalls.
// Learn more about service workers: https://cra.link/PWA
unregister()

// Reloads page when a dynamic import fails (when we release a new version)
// https://vitejs.dev/guide/build#load-error-handling
globalThis.addEventListener('vite:preloadError', (event) => {
  event.preventDefault()
  globalThis.location.reload()
})
