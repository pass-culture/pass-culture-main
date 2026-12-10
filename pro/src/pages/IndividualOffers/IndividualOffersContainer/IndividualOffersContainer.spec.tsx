import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { api } from '@/apiClient/api'
import { OfferStatus } from '@/apiClient/v1'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { IndividualOffersContainer } from './IndividualOffersContainer'

const count = (total: number) => ({
  total,
  totalIsCapped: false,
  countByStatusGroup: null,
})
const emptyResponse = {
  offers: [],
  nextCursor: null,
  total: 0,
  totalIsCapped: false,
}

describe('IndividualOffersContainer', () => {
  afterEach(() => vi.restoreAllMocks())

  it('loads venue counts, changes category and status, and requests matching offers', async () => {
    const getOffersCounts = vi
      .spyOn(api, 'getOffersCounts')
      .mockResolvedValue({ things: count(1), events: count(1) })
    const listThingOffers = vi
      .spyOn(api, 'listThingOffers')
      .mockResolvedValue(emptyResponse)
    const listEventOffers = vi
      .spyOn(api, 'listEventOffers')
      .mockResolvedValue(emptyResponse)
    const user = userEvent.setup()

    renderWithProviders(<IndividualOffersContainer />, {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
        },
      },
    })

    expect(
      await screen.findByText("Aucune offre publiée pour l'instant")
    ).toBeInTheDocument()
    expect(getOffersCounts).toHaveBeenCalledWith({ query: { venueId: 17 } })

    await user.click(screen.getByRole('button', { name: 'En attente' }))
    expect(
      await screen.findByText("Aucune offre en attente pour l'instant")
    ).toBeInTheDocument()

    await user.click(screen.getByRole('tab', { name: 'Évènement' }))
    await waitFor(() => {
      expect(listEventOffers).toHaveBeenCalledWith({
        query: {
          venueId: 17,
          status: OfferStatus.SCHEDULED,
          cursor: null,
          limit: 3,
        },
      })
    })

    await user.click(screen.getByRole('button', { name: 'Archivées' }))
    expect(
      await screen.findByText("Aucune offre archivée pour l'instant")
    ).toBeInTheDocument()
    expect(listThingOffers).toHaveBeenCalledWith({
      query: {
        venueId: 17,
        status: OfferStatus.SOLD_OUT,
        cursor: null,
        limit: 3,
      },
    })
  })

  it('shows the page-level empty state when neither category has offers', async () => {
    vi.spyOn(api, 'getOffersCounts').mockResolvedValue({
      things: count(0),
      events: count(0),
    })

    renderWithProviders(<IndividualOffersContainer />, {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
        },
      },
    })

    expect(
      await screen.findByText("Vous n'avez pas encore créé d'offre")
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'Créer une offre' })
    ).toHaveAttribute('href', '/offre/individuelle/creation/description')
  })
})
