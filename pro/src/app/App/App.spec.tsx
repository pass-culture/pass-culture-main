import { setUser } from '@sentry/browser'
import { act, screen } from '@testing-library/react'
import { Link, Route, Routes } from 'react-router'
import useSWR from 'swr'

import {
  api,
  BACKEND_VERSION_HIGHER_EVENT,
  BACKEND_VERSION_LOWER_EVENT,
} from '@/apiClient/api'
import { App } from '@/app/App/App'
import * as useAnalytics from '@/app/App/analytics/firebase'
import * as orejime from '@/app/App/analytics/orejime'
import { GET_OFFER_QUERY_KEY } from '@/commons/config/swrQueryKeys'
import { GET_DATA_ERROR_MESSAGE } from '@/commons/core/shared/constants'
import * as useSnackBar from '@/commons/hooks/useSnackBar'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import {
  type RenderWithProvidersOptions,
  renderWithProviders,
} from '@/commons/utils/renderWithProviders'

vi.mock('@/app/App/analytics/firebase', () => ({ useFirebase: vi.fn() }))
vi.mock('@/app/App/hook/useLogNavigation', () => ({
  useLogNavigation: vi.fn(),
}))
vi.mock('@/app/App/hook/useLogExtraProData', () => ({
  useLogExtraProData: vi.fn(),
}))
vi.mock('@/app/App/hook/usePageTitle', () => ({ usePageTitle: vi.fn() }))
vi.mock('@sentry/browser', () => ({ setUser: vi.fn() }))
vi.mock('@/commons/utils/config', async () => ({
  ...(await vi.importActual('@/commons/utils/config')),
  API_URL: 'https://backend.example',
  IS_DEV: false,
  VITE_APP_VERSION: 'current-version',
}))

function TestBrokenCallComponent() {
  useSWR([GET_OFFER_QUERY_KEY], () => api.getOffer({ path: { offer_id: 17 } }))

  return 'broken page'
}

const renderApp = (options?: RenderWithProvidersOptions) =>
  renderWithProviders(
    <>
      <div id={'root'} />

      <Routes>
        <Route path="/" element={<App />}>
          <Route
            path="/"
            element={
              <>
                <p>Sub component</p>
                <Link to="/offres">Go to offers</Link>
              </>
            }
          />
          <Route path="/adage-iframe" element={<p>ADAGE</p>} />
          <Route path="/offres" element={<p>Offres</p>} />
          <Route path="/connexion" element={<p>Login page</p>} />
          <Route
            path="/inscription/structure/recherche"
            element={<p>Onboarding page</p>}
          />
          <Route path="/broken-page" element={<TestBrokenCallComponent />} />
          <Route path="/404" element={<p>404 page</p>} />
          <Route path="/accueil" element={<p>accueil</p>} />
          <Route path="/onboarding" element={<p>onboarding didactique</p>} />
        </Route>
      </Routes>
    </>,
    {
      initialRouterEntries: ['/'],
      user: sharedCurrentUserFactory(),
      ...options,
    }
  )

const user = sharedCurrentUserFactory({ hasUserOfferer: true })

describe('App', () => {
  beforeEach(() => {
    vi.spyOn(window, 'scrollTo')
    vi.spyOn(api, 'listFeatures').mockResolvedValue([])
  })

  it('should render App and children components when isMaintenanceActivated is false', async () => {
    renderApp({ user })

    expect(await screen.findByText('Sub component')).toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: 'Mise à jour en cours' })
    ).toBeNull()
    expect(setUser).toHaveBeenCalledWith({
      id: user.id.toString(),
    })
  })

  it('should not initialize firebase on the adage iframe', async () => {
    vi.spyOn(orejime, 'useOrejime').mockImplementation(() => ({
      consentedToBeamer: false,
      consentedToFirebase: false,
    }))

    const useAnalyticsSpy = vi
      .spyOn(useAnalytics, 'useFirebase')
      .mockImplementation(() => {})

    renderApp({ initialRouterEntries: ['/adage-iframe'] })

    await screen.findByText('ADAGE')

    expect(useAnalyticsSpy).not.toHaveBeenCalledWith(
      expect.objectContaining({ isCookieEnabled: true })
    )
  })

  it('should display the refresh page when the API detects a backend too high for the front', async () => {
    renderApp()

    act(() => {
      window.dispatchEvent(new Event(BACKEND_VERSION_HIGHER_EVENT))
    })

    expect(
      await screen.findByRole('heading', {
        name: 'Une mise à jour est disponible',
      })
    ).toBeInTheDocument()
  })

  it('should display the standby page when the API detects a backend too low for the front', async () => {
    renderApp()

    act(() => {
      window.dispatchEvent(new Event(BACKEND_VERSION_LOWER_EVENT))
    })

    expect(
      await screen.findByRole('heading', {
        name: 'Mise à jour en cours',
      })
    ).toBeInTheDocument()
  })

  it('should redirect to page 404 when api has not found', async () => {
    vi.spyOn(api, 'getOffer').mockRejectedValueOnce({
      status: 404,
      name: 'ApiError',
      message: 'oh no',
    })
    const user = sharedCurrentUserFactory({ hasUserOfferer: true })

    renderApp({
      initialRouterEntries: ['/broken-page'],
      user,
    })

    expect(await screen.findByText('broken page')).toBeInTheDocument()

    expect(await screen.findByText('404 page')).toBeInTheDocument()
  })

  it('should not redirect to page 404 when api has not found on adage-iframe', async () => {
    vi.spyOn(api, 'getOffer').mockRejectedValueOnce({
      status: 404,
      name: 'ApiError',
      message: 'oh no',
    })
    const user = sharedCurrentUserFactory({ hasUserOfferer: true })

    renderApp({
      initialRouterEntries: ['/adage-iframe'],
      user,
    })

    expect(await screen.findByText('ADAGE')).toBeInTheDocument()
    expect(screen.queryByText('404 page')).not.toBeInTheDocument()
  })

  it('should display snackbar error when api error is not 404', async () => {
    const snackBarError = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockImplementation(() => ({
      success: vi.fn(),
      error: snackBarError,
    }))

    vi.spyOn(api, 'getOffer').mockRejectedValueOnce({
      status: 500,
      name: 'ApiError',
      message: 'Internal server error',
    })
    const user = sharedCurrentUserFactory({ hasUserOfferer: true })

    renderApp({
      initialRouterEntries: ['/broken-page'],
      user,
    })

    expect(await screen.findByText('broken page')).toBeInTheDocument()
    expect(snackBarError).toHaveBeenCalledWith(GET_DATA_ERROR_MESSAGE)
    expect(screen.queryByText('404 page')).not.toBeInTheDocument()
  })

  describe('retries', () => {
    const renderBrokenPageAndWait = async () => {
      renderApp({
        initialRouterEntries: ['/broken-page'],
        user: sharedCurrentUserFactory({ hasUserOfferer: true }),
      })

      expect(await screen.findByText('broken page')).toBeInTheDocument()
      // SWR waits at most ~15s before its first retry
      await act(async () => {
        await vi.advanceTimersByTimeAsync(60_000)
      })
    }

    beforeEach(() => {
      vi.useFakeTimers({ shouldAdvanceTime: true })
    })

    afterEach(() => {
      vi.useRealTimers()
    })

    it.each([403, 422])(
      'should not retry the call when the api answers a %i client error',
      async (status) => {
        const getOffer = vi.spyOn(api, 'getOffer').mockRejectedValue({
          status,
          name: 'ApiError',
          message: 'client error',
        })

        await renderBrokenPageAndWait()

        expect(getOffer).toHaveBeenCalledTimes(1)
      }
    )

    it.each([408, 429, 500])(
      'should retry the call when the api answers a %i error',
      async (status) => {
        const getOffer = vi
          .spyOn(api, 'getOffer')
          .mockRejectedValue({ status, name: 'ApiError', message: 'retryable' })

        await renderBrokenPageAndWait()

        expect(getOffer.mock.calls.length).toBeGreaterThan(1)
      }
    )
  })
})
