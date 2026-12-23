import { screen } from '@testing-library/react'

import { AdageFrontRoles, type AuthenticatedResponse } from '@/apiClient/adage'
import { apiAdage } from '@/apiClient/api'
import {
  defaultAdageUser,
  defaultEducationalInstitution,
} from '@/commons/utils/factories/adageFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { AdageUserContextProvider } from '@/pages/AdageIframe/app/providers/AdageUserContext'

import { AppLayout } from '../AppLayout'

vi.mock('@/apiClient/api', () => ({
  apiAdage: {
    getEducationalInstitutionWithBudget: vi.fn(),
    logHeaderLinkClick: vi.fn(),
  },
}))

vi.mock('../../AdageDiscovery/AdageDiscovery', () => ({
  AdageDiscovery: () => <div>Page découverte</div>,
}))
vi.mock('../../OffersInstantSearch/OffersInstantSearch', () => ({
  OffersInstantSearch: () => <div>Page recherche</div>,
}))
vi.mock('../../OffersForInstitution/OffersForMyInstitution', () => ({
  OffersForMyInstitution: () => <div>Page établissement</div>,
}))
vi.mock('../../OffersFavorites/OffersFavorites', () => ({
  OffersFavorites: () => <div>Page favoris</div>,
}))
vi.mock('../../OfferInfos/OfferInfos', () => ({
  OfferInfos: () => <div>Page offre</div>,
}))

const renderLayout = (
  path: string,
  user: AuthenticatedResponse = {
    ...defaultAdageUser,
    role: AdageFrontRoles.READONLY,
  }
) =>
  renderWithProviders(
    <AdageUserContextProvider adageUser={user}>
      <AppLayout />
    </AdageUserContextProvider>,
    { initialRouterEntries: [path] },
    '/adage-iframe/*'
  )

describe('AppLayout budget warning', () => {
  beforeEach(() => {
    vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it.each([
    ['/adage-iframe/recherche', 'Page recherche'],
    ['/adage-iframe/mon-etablissement', 'Page établissement'],
    ['/adage-iframe/mes-favoris', 'Page favoris'],
    ['/adage-iframe/recherche/offre/123', 'Page offre'],
  ])('shows the warning once on %s', (path, page) => {
    vi.spyOn(Date, 'now').mockReturnValue(
      new Date('2027-01-02T12:00:00Z').getTime()
    )
    renderLayout(path)

    expect(screen.getByText(page)).toBeVisible()
    expect(
      screen.getAllByText('Informations sur les crédits 2027')
    ).toHaveLength(1)
    expect(
      screen.getByText(
        'Les crédits pass Culture de votre établissement pour la 2e période de l’année scolaire 2026-2027 ne sont pas encore disponibles. Vous ne pouvez donc pas réserver d’actions payantes. Les réservations d’actions gratuites, les pré-réservations et les prises de contact avec des partenaires culturels sont toujours possibles.'
      )
    ).toBeVisible()
    expect(apiAdage.getEducationalInstitutionWithBudget).not.toHaveBeenCalled()
  })

  it.each(['/adage-iframe/decouverte', '/adage-iframe/decouverte/'])(
    'leaves the discovery warning to the discovery page at %s',
    (path) => {
      vi.spyOn(Date, 'now').mockReturnValue(
        new Date('2027-01-02T12:00:00Z').getTime()
      )
      renderLayout(path)

      expect(screen.getByText('Page découverte')).toBeVisible()
      expect(
        screen.queryByText('Informations sur les crédits 2027')
      ).not.toBeInTheDocument()
    }
  )

  it.each([0, 1000])(
    'shows the warning with a budget of %s',
    async (budget) => {
      vi.spyOn(Date, 'now').mockReturnValue(
        new Date('2027-01-02T12:00:00Z').getTime()
      )
      vi.mocked(apiAdage.getEducationalInstitutionWithBudget).mockResolvedValue(
        {
          ...defaultEducationalInstitution,
          budget,
        }
      )
      renderLayout('/adage-iframe/mon-etablissement', {
        ...defaultAdageUser,
        role: AdageFrontRoles.REDACTOR,
      })

      expect(await screen.findByText('Solde prévisionnel')).toBeVisible()
      expect(
        screen.getAllByText('Informations sur les crédits 2027')
      ).toHaveLength(1)
    }
  )

  it.each([
    ['2027-01-01T22:59:59Z', false],
    ['2027-01-01T23:00:00Z', true],
  ])('shows the warning at %s: %s', (date, visible) => {
    vi.spyOn(Date, 'now').mockReturnValue(new Date(date).getTime())
    renderLayout('/adage-iframe/recherche')

    expect(
      Boolean(screen.queryByText('Informations sur les crédits 2027'))
    ).toBe(visible)
  })
})
