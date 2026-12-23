import { screen, waitForElementToBeRemoved } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { axe } from 'vitest-axe'

import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { IndividualOfferWizard } from '@/pages/IndividualOfferWizard/IndividualOfferWizard'

vi.mock('@/apiClient/api', () => ({
  api: {
    getCategories: vi.fn(),
    getVenueHeadlineOffer: vi.fn().mockResolvedValue(null),
  },
}))

const renderOffer = (initialRoute = '/') => {
  return renderWithProviders(
    <Routes>
      <Route path="/" element={<IndividualOfferWizard />} />
      <Route path="/onboarding" element={<IndividualOfferWizard />} />
      <Route
        path="/offre/individuelle/1/creation/description"
        element={<IndividualOfferWizard />}
      />
      <Route
        path="/offre/individuelle/1/edition/description"
        element={<IndividualOfferWizard />}
      />
    </Routes>,
    {
      initialRouterEntries: [initialRoute],
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 2 }),
        },
      },
    }
  )
}

describe('IndividualOfferWizard', () => {
  it('should render without accessibility violations', async () => {
    const { container } = renderOffer()

    await waitForElementToBeRemoved(() => screen.queryAllByTestId('spinner'))
    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display with the lateral bar in edition', async () => {
    renderOffer('/offre/individuelle/1/edition/description')
    expect(await screen.findByTestId('lateral-panel')).toBeInTheDocument()
  })

  it('should display without the lateral bar in creation', async () => {
    renderOffer('/offre/individuelle/1/creation/description')

    await waitForElementToBeRemoved(() => screen.queryAllByTestId('spinner'))
    expect(screen.queryByTestId('lateral-panel')).not.toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'Revenir à l’Espace partenaire' })
    ).toHaveAttribute('href', '/accueil')
  })

  it('should not render when the offer is not set', async () => {
    renderOffer('/onboarding')

    await waitForElementToBeRemoved(() => screen.queryAllByTestId('spinner'))
    expect(screen.queryByTestId('lateral-panel')).not.toBeInTheDocument()
    // The partner space is not accessible before the end of the onboarding.
    expect(
      screen.queryByRole('link', { name: 'Revenir à l’Espace partenaire' })
    ).not.toBeInTheDocument()
  })
})
