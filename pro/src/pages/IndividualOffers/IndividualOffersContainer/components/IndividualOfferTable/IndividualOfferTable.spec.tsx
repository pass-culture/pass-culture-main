import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {
  listThingOffersResponseModel,
  thingOfferResponseModel,
} from 'commons/utils/factories/individualApiFactories'
import { PendingOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PendingOffersTables'
import { PublishedOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PublishedOffersTables'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import { type ListThingOffersResponseModel, OfferStatus } from '@/apiClient/v1'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { ArchivedOffersTables } from './ArchivedOffersTables'
import { IndividualOfferTable } from './IndividualOfferTable'

const renderTable = (
  doApiCall: (cursor: string | null) => Promise<ListThingOffersResponseModel>,
  offerStatus: OfferStatus
) =>
  renderWithProviders(
    <IndividualOfferTable
      label="Offers"
      isThing
      offerStatus={offerStatus}
      doApiCall={doApiCall}
      searchButtonId="id"
    />,
    {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }),
        },
      },
    }
  )

describe('IndividualOfferTable', () => {
  it('should render without accessibility violations', async () => {
    const doApiCall = vi
      .fn<(cursor: string | null) => Promise<ListThingOffersResponseModel>>()
      .mockResolvedValueOnce(
        listThingOffersResponseModel({
          offers: [thingOfferResponseModel({ id: 1, name: 'First offer' })],
          nextCursor: 'next-page',
        })
      )

    const { container } = renderTable(doApiCall, OfferStatus.ACTIVE)

    expect(doApiCall).toHaveBeenCalled()
    expect(
      await screen.findByRole('link', { name: 'First offer' })
    ).toBeInTheDocument()

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should append cursor results and stop when the response has no next cursor', async () => {
    const doApiCall = vi
      .fn<(cursor: string | null) => Promise<ListThingOffersResponseModel>>()
      .mockResolvedValueOnce(
        listThingOffersResponseModel({
          offers: [thingOfferResponseModel({ id: 1, name: 'First offer' })],
          nextCursor: 'next-page',
        })
      )
      .mockResolvedValueOnce(
        listThingOffersResponseModel({
          offers: [thingOfferResponseModel({ id: 2, name: 'Second offer' })],
          nextCursor: null,
        })
      )
    const user = userEvent.setup()

    renderTable(doApiCall, OfferStatus.ACTIVE)

    expect(
      await screen.findByRole('link', { name: 'First offer' })
    ).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Voir plus' }))

    expect(
      await screen.findByRole('link', { name: 'Second offer' })
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'First offer' })
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Voir plus' })).toBeNull()
    expect(doApiCall).toHaveBeenNthCalledWith(1, null)
    expect(doApiCall).toHaveBeenNthCalledWith(2, 'next-page')
  })

  it('should reload the first page after deactivating an offer from a later page', async () => {
    let deactivated = false
    vi.spyOn(api, 'patchOffersActiveStatus').mockImplementation(() => {
      deactivated = true
      return Promise.resolve()
    })
    const doApiCall = vi.fn(async (cursor: string | null) =>
      listThingOffersResponseModel({
        offers: cursor
          ? [thingOfferResponseModel({ id: 2, name: 'Second offer' })]
          : [thingOfferResponseModel({ id: 1, name: 'First offer' })],
        nextCursor: cursor || deactivated ? null : 'next-page',
      })
    )
    const user = userEvent.setup()
    renderTable(doApiCall, OfferStatus.ACTIVE)

    await screen.findByRole('link', { name: 'First offer' })
    await user.click(screen.getByRole('button', { name: 'Voir plus' }))
    await screen.findByRole('link', { name: 'Second offer' })
    await user.click(
      screen.getAllByRole('button', { name: 'Voir les actions' })[1]
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Désactiver l’offre' })
    )
    await user.click(screen.getByRole('button', { name: 'Désactiver l’offre' }))

    await waitFor(() => {
      expect(
        screen.queryByRole('link', { name: 'Second offer' })
      ).not.toBeInTheDocument()
      expect(
        screen.getByRole('link', { name: 'First offer' })
      ).toBeInTheDocument()
      expect(
        screen.queryByRole('button', { name: 'Voir plus' })
      ).not.toBeInTheDocument()
    })
    expect(doApiCall).toHaveBeenLastCalledWith(null)
  })

  it('should reload the first page after deleting a draft from a later page', async () => {
    let deleted = false
    const deleteDraft = vi
      .spyOn(api, 'deleteDraftOffers')
      .mockImplementation(() => {
        deleted = true
        return Promise.resolve()
      })
    const doApiCall = vi.fn(async (cursor: string | null) =>
      listThingOffersResponseModel({
        offers: cursor
          ? [thingOfferResponseModel({ id: 2, name: 'Second offer' })]
          : [thingOfferResponseModel({ id: 1, name: 'First offer' })],
        nextCursor: cursor || deleted ? null : 'next-page',
      })
    )
    const user = userEvent.setup()
    renderTable(doApiCall, OfferStatus.DRAFT)

    await screen.findByRole('link', { name: 'First offer' })
    await user.click(screen.getByRole('button', { name: 'Voir plus' }))
    await screen.findByRole('link', { name: 'Second offer' })
    await user.click(
      screen.getAllByRole('button', { name: /^Voir les actions de l’offre/ })[1]
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Supprimer l’offre' })
    )
    await user.click(screen.getByRole('button', { name: 'Annuler' }))
    expect(deleteDraft).not.toHaveBeenCalled()
    await user.click(
      screen.getAllByRole('button', { name: /^Voir les actions de l’offre/ })[1]
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Supprimer l’offre' })
    )
    await user.click(
      screen.getByRole('button', { name: 'Supprimer ce brouillon' })
    )

    await waitFor(() => {
      expect(
        screen.queryByRole('link', { name: 'Second offer' })
      ).not.toBeInTheDocument()
      expect(
        screen.getByRole('link', { name: 'First offer' })
      ).toBeInTheDocument()
      expect(
        screen.queryByRole('button', { name: 'Voir plus' })
      ).not.toBeInTheDocument()
    })
    expect(deleteDraft).toHaveBeenCalledWith({ body: { ids: [2] } })
    expect(doApiCall).toHaveBeenLastCalledWith(null)
  })

  it('should not render a table when there are no offers', async () => {
    const doApiCall = vi.fn().mockResolvedValueOnce(
      listThingOffersResponseModel({
        offers: [],
        nextCursor: undefined,
        total: 0,
      })
    )

    renderTable(doApiCall, OfferStatus.ACTIVE)

    await waitFor(() => expect(doApiCall).toHaveBeenCalledWith(null))
    expect(screen.queryByRole('button', { name: 'Offers' })).toBeNull()
  })
})

describe('TypedOffersTables', () => {
  const counts = {
    things: { total: 1, totalIsCapped: false, countByStatusGroup: null },
    events: { total: 1, totalIsCapped: false, countByStatusGroup: null },
  }
  const emptyResponse = {
    offers: [],
    nextCursor: null,
    total: 0,
    totalIsCapped: false,
  }
  describe('ArchivedOffersTables', () => {
    it('should query all archived sub-statuses and show the empty message', async () => {
      const listOffers = vi
        .spyOn(api, 'listThingOffers')
        .mockResolvedValue(emptyResponse)

      renderWithProviders(
        <ArchivedOffersTables isThing counts={counts} searchButtonId="id" />,
        {
          storeOverrides: {
            user: {
              selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
            },
          },
        }
      )

      expect(
        await screen.findByText("Aucune offre archivée pour l'instant")
      ).toBeInTheDocument()
      await waitFor(() => {
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.EXPIRED,
            cursor: null,
            limit: 3,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.INACTIVE,
            cursor: null,
            limit: 3,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.REJECTED,
            cursor: null,
            limit: 3,
          },
        })
      })
    })
  })

  describe('PendingOffersTables', () => {
    afterEach(() => vi.restoreAllMocks())

    it('should query event offers by pending sub-status and show the empty message', async () => {
      const listOffers = vi
        .spyOn(api, 'listEventOffers')
        .mockResolvedValue(emptyResponse)

      renderWithProviders(
        <PendingOffersTables
          isThing={false}
          counts={counts}
          searchButtonId="id"
        />,
        {
          storeOverrides: {
            user: {
              selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
            },
          },
        }
      )

      expect(
        await screen.findByText("Aucune offre en attente pour l'instant")
      ).toBeInTheDocument()
      await waitFor(() => {
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.SCHEDULED,
            cursor: null,
            limit: 3,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.DRAFT,
            cursor: null,
            limit: 3,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.PENDING,
            cursor: null,
            limit: 3,
          },
        })
      })
    })
  })

  describe('PublishedOffersTables', () => {
    afterEach(() => vi.restoreAllMocks())

    it('should query thing offers by published sub-status and show the empty message', async () => {
      const listOffers = vi
        .spyOn(api, 'listThingOffers')
        .mockResolvedValue(emptyResponse)

      renderWithProviders(
        <PublishedOffersTables isThing counts={counts} searchButtonId="id" />,
        {
          storeOverrides: {
            user: {
              selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
            },
          },
        }
      )

      expect(
        await screen.findByText("Aucune offre publiée pour l'instant")
      ).toBeInTheDocument()
      await waitFor(() => {
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.SOLD_OUT,
            cursor: null,
            limit: 3,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.ACTIVE,
            cursor: null,
            limit: 3,
          },
        })
      })
    })
  })
})
