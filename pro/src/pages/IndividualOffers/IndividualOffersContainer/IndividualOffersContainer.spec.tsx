import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {
  eventOfferResponseModel,
  listEventOffersResponseModel,
  listThingOffersResponseModel,
  thingOfferResponseModel,
} from 'commons/utils/factories/individualApiFactories'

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

    await user.click(screen.getByRole('tab', { name: 'Évènement (1)' }))
    await waitFor(() => {
      expect(listEventOffers).toHaveBeenCalledWith({
        query: {
          venueId: 17,
          status: OfferStatus.SCHEDULED,
          cursor: null,
          limit: 3,
          orderByDesc: false,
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
        orderByDesc: false,
      },
    })
  })

  it('shares a single counts request between the filtered, default and unfiltered counts', async () => {
    const getOffersCounts = vi
      .spyOn(api, 'getOffersCounts')
      .mockResolvedValue({ things: count(1), events: count(1) })
    vi.spyOn(api, 'listThingOffers').mockResolvedValue(emptyResponse)

    renderWithProviders(<IndividualOffersContainer />, {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
        },
      },
    })

    expect(
      await screen.findByRole('tab', { name: 'Biens (1)' })
    ).toBeInTheDocument()
    expect(getOffersCounts).toHaveBeenCalledTimes(1)
  })

  it('displays the "+" inside the parentheses when the counts are capped', async () => {
    const cappedCount = {
      total: 100,
      totalIsCapped: true,
      countByStatusGroup: null,
    }
    vi.spyOn(api, 'getOffersCounts').mockResolvedValue({
      things: cappedCount,
      events: cappedCount,
    })
    vi.spyOn(api, 'listThingOffers').mockResolvedValue(emptyResponse)
    vi.spyOn(api, 'listEventOffers').mockResolvedValue(emptyResponse)

    renderWithProviders(<IndividualOffersContainer />, {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
        },
      },
    })

    expect(
      await screen.findByRole('tab', { name: 'Biens (100+)' })
    ).toBeInTheDocument()
    expect(
      screen.getByRole('tab', { name: 'Évènement (100+)' })
    ).toBeInTheDocument()
  })

  it('handle sort change', async () => {
    vi.spyOn(api, 'getOffersCounts').mockResolvedValue({
      things: count(1),
      events: count(1),
    })
    const listThingOffers = vi
      .spyOn(api, 'listThingOffers')
      .mockResolvedValueOnce(emptyResponse) // Soldout call
      .mockResolvedValueOnce(
        listThingOffersResponseModel({
          offers: [thingOfferResponseModel({ id: 1, name: 'thing 1' })],
        })
      )
      .mockResolvedValueOnce(emptyResponse) // soldout call after sort change
      .mockResolvedValueOnce(
        listThingOffersResponseModel({
          offers: [thingOfferResponseModel({ id: 2, name: 'thing 2' })],
        })
      )
    const listEventOffers = vi
      .spyOn(api, 'listEventOffers')
      .mockResolvedValueOnce(emptyResponse)
      .mockResolvedValueOnce(
        listEventOffersResponseModel({
          offers: [eventOfferResponseModel({ id: 1, name: 'event 2' })],
        })
      )
      .mockResolvedValueOnce(emptyResponse)
      .mockResolvedValueOnce(
        listEventOffersResponseModel({
          offers: [eventOfferResponseModel({ id: 2, name: 'event 1' })],
        })
      )
    const user = userEvent.setup()

    renderWithProviders(<IndividualOffersContainer />, {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
        },
      },
    })

    await waitFor(() => {
      expect(listThingOffers).toHaveBeenCalledWith({
        query: {
          venueId: 17,
          status: OfferStatus.ACTIVE,
          cursor: null,
          limit: 3,
          orderByDesc: false,
        },
      })
    })

    expect(
      await within((await screen.findAllByTestId('table-row'))[0]).findByRole(
        'link',
        { name: /thing 1/ }
      )
    ).toBeVisible()
    await user.click(screen.getByRole('button', { name: /Trier/ }))
    await waitFor(() => {
      expect(listThingOffers).toHaveBeenCalledWith({
        query: {
          venueId: 17,
          status: OfferStatus.ACTIVE,
          cursor: null,
          limit: 3,
          orderByDesc: true,
        },
      })
    })
    expect(
      await within((await screen.findAllByTestId('table-row'))[0]).findByRole(
        'link',
        { name: /thing 2/ }
      )
    ).toBeVisible()

    await user.click(screen.getByRole('tab', { name: 'Évènement (1)' }))
    await waitFor(() => {
      expect(listEventOffers).toHaveBeenCalledWith({
        query: {
          venueId: 17,
          status: OfferStatus.ACTIVE,
          cursor: null,
          limit: 3,
          orderByDesc: false,
        },
      })
    })
    expect(
      await within((await screen.findAllByTestId('table-row'))[0]).findByRole(
        'link',
        { name: /event 2/ }
      )
    ).toBeVisible()
    await user.click(screen.getByRole('button', { name: /Trier/ }))
    await waitFor(() => {
      expect(listEventOffers).toHaveBeenCalledWith({
        query: {
          venueId: 17,
          status: OfferStatus.ACTIVE,
          cursor: null,
          limit: 3,
          orderByDesc: true,
        },
      })
    })
    expect(await screen.findAllByRole('link', { name: /event 1/ })).toBeTruthy()
    expect(
      await within((await screen.findAllByTestId('table-row'))[0]).findByRole(
        'link',
        { name: /event 1/ }
      )
    ).toBeVisible()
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
