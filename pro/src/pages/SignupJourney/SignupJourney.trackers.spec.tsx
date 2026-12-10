import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import * as useAnalytics from '@/app/App/analytics/firebase'
import { routesSignupJourney } from '@/app/AppRouter/subroutesSignupJourneyMap'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import * as logoutModule from '@/commons/store/user/dispatchers/logout'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { SignupJourney } from './SignupJourney'

const renderSignupJourney = () => {
  return renderWithProviders(null, {
    user: sharedCurrentUserFactory(),
    initialRouterEntries: ['/inscription/structure/recherche'],
    routes: [
      {
        path: '/inscription/structure',
        element: <SignupJourney />,
        hydrateFallbackElement: <></>,
        children: routesSignupJourney.map((route) => ({
          ...route,
          loader: undefined,
        })),
      },
      { path: '/connexion', element: <div>Connexion</div> },
    ],
  })
}
const mockLogEvent = vi.fn()

describe('SignupJourney::trackers', () => {
  it('should render without accessibility violations', async () => {
    const { container } = renderSignupJourney()

    await screen.findByTestId('profile-button')
    expect(await axe(container)).toHaveNoViolations()
  })

  it('should track logout', async () => {
    vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
      logEvent: mockLogEvent,
    }))
    const logoutSpy = vi
      .spyOn(logoutModule, 'logout')
      .mockImplementation(vi.fn())

    renderSignupJourney()

    await userEvent.click(await screen.findByTestId('profile-button'))
    await userEvent.click(screen.getByText('Se déconnecter'))

    expect(logoutSpy).toHaveBeenCalledTimes(1)
    expect(mockLogEvent).toHaveBeenCalledTimes(1)
    expect(mockLogEvent).toHaveBeenNthCalledWith(1, Events.CLICKED_LOGOUT)
  })
})
