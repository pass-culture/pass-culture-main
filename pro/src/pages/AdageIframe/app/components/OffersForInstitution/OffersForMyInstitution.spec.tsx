import { screen, waitForElementToBeRemoved } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { AdageFrontRoles } from '@/apiClient/adage'
import { apiAdage } from '@/apiClient/api'
import {
  defaultAdageUser,
  defaultCollectiveOffer,
} from '@/commons/utils/factories/adageFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { AdageUserContextProvider } from '@/pages/AdageIframe/app/providers/AdageUserContext'

import { OffersForMyInstitution } from './OffersForMyInstitution'

vi.mock('@/apiClient/api', () => ({
  apiAdage: {
    getCollectiveOffersForMyInstitution: vi.fn(),
    saveRedactorPreferences: vi.fn(),
  },
}))

const renderOffersForMyInstitution = (
  user = defaultAdageUser,
  features?: string[]
) => {
  return renderWithProviders(
    <AdageUserContextProvider adageUser={user}>
      <OffersForMyInstitution />
    </AdageUserContextProvider>,
    { features }
  )
}

describe('OffersInstitutionList', () => {
  it('should render without accessibility violations', async () => {
    const { container } = renderOffersForMyInstitution({
      ...defaultAdageUser,
      offersCount: 0,
    })

    await waitForElementToBeRemoved(() => screen.queryAllByTestId('spinner'))
    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display no result page', async () => {
    vi.spyOn(
      apiAdage,
      'getCollectiveOffersForMyInstitution'
    ).mockResolvedValueOnce({ collectiveOffers: [] })

    renderOffersForMyInstitution({ ...defaultAdageUser, offersCount: 0 })

    await waitForElementToBeRemoved(() => screen.queryAllByTestId('spinner'))

    expect(
      screen.getByText('Vous n’avez pas d’offre à préréserver')
    ).toBeVisible()
  })

  it('should display list of offers for my institution', async () => {
    vi.spyOn(
      apiAdage,
      'getCollectiveOffersForMyInstitution'
    ).mockResolvedValueOnce({ collectiveOffers: [defaultCollectiveOffer] })

    renderOffersForMyInstitution()

    await waitForElementToBeRemoved(() => screen.queryAllByTestId('spinner'))

    expect(screen.getByText(defaultCollectiveOffer.name)).toBeVisible()
  })

  it('should show an offer card', async () => {
    vi.spyOn(
      apiAdage,
      'getCollectiveOffersForMyInstitution'
    ).mockResolvedValueOnce({ collectiveOffers: [defaultCollectiveOffer] })

    renderOffersForMyInstitution(defaultAdageUser)

    await waitForElementToBeRemoved(() => screen.queryAllByTestId('spinner'))
    expect(
      screen.getByRole('link', { name: defaultCollectiveOffer.name })
    ).toBeVisible()
  })

  describe('survey satisfaction', () => {
    it('should display survey satisfaction', async () => {
      renderOffersForMyInstitution(defaultAdageUser)

      const surveySatisfaction = await screen.findByText(
        'Enquête de satisfaction'
      )
      expect(surveySatisfaction).toBeVisible()
    })

    it('should not display survey satisfaction if user role readonly', () => {
      renderOffersForMyInstitution({
        ...defaultAdageUser,
        role: AdageFrontRoles.READONLY,
      })

      const surveySatisfaction = screen.queryByText('Enquête de satisfaction')
      expect(surveySatisfaction).not.toBeInTheDocument()
    })

    it('should not display survey satisfaction', () => {
      renderOffersForMyInstitution({
        ...defaultAdageUser,
        preferences: { feedback_form_closed: true },
      })

      const surveySatisfaction = screen.queryByText('Enquête de satisfaction')
      expect(surveySatisfaction).not.toBeInTheDocument()
    })

    it('should hide survey satisfaction when closed', async () => {
      const user = userEvent.setup()

      renderOffersForMyInstitution(defaultAdageUser)

      await screen.findByText('Enquête de satisfaction')

      const closeButton = screen.getByRole('button', {
        name: 'J’ai déjà répondu',
      })

      await user.click(closeButton)

      expect(
        screen.queryByText('Enquête de satisfaction')
      ).not.toBeInTheDocument()
    })
  })
})
