import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { IndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import {
  getIndividualOfferFactory,
  individualOfferContextValuesFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { Component as IndividualOfferV2Publication } from './IndividualOfferV2Publication'

const OFFER_ID = 12

const renderPublication = (isOnboarding = false) => {
  const baseUrl = isOnboarding ? '/onboarding' : ''

  return renderWithProviders(null, {
    initialRouterEntries: [
      `${baseUrl}/offre/individuelle/v2/${OFFER_ID}/creation/publication`,
    ],
    routes: [
      {
        path: `${baseUrl}/offre/individuelle/v2/:offerId/creation/publication`,
        element: (
          <IndividualOfferContext.Provider
            value={individualOfferContextValuesFactory({
              offer: getIndividualOfferFactory({ id: OFFER_ID }),
            })}
          >
            <IndividualOfferV2Publication />
          </IndividualOfferContext.Provider>
        ),
      },
      {
        path: `${baseUrl}/offre/individuelle/v2/:offerId/creation/recapitulatif`,
        element: <h2>Récapitulatif</h2>,
      },
    ],
  })
}

describe('<IndividualOfferV2Publication />', () => {
  it('should have no accessibility violations', async () => {
    const { container } = renderPublication()

    expect(await axe(container)).toHaveNoViolations()
  })

  it.each([
    { isOnboarding: false, baseUrl: '' },
    { isOnboarding: true, baseUrl: '/onboarding' },
  ])(
    'should navigate to the summary step when clicking on previous step (onboarding: $isOnboarding)',
    async ({ isOnboarding, baseUrl }) => {
      const user = userEvent.setup()
      const { router } = renderPublication(isOnboarding)

      await user.click(screen.getByRole('button', { name: 'Étape précédente' }))

      expect(router.state.location.pathname).toBe(
        `${baseUrl}/offre/individuelle/v2/${OFFER_ID}/creation/recapitulatif`
      )
      expect(
        screen.getByRole('heading', { name: 'Récapitulatif' })
      ).toBeInTheDocument()
    }
  )
})
