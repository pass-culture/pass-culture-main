import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {
  listThingOffersResponseModel,
  thingOfferResponseModel,
} from 'commons/utils/factories/individualApiFactories'
import {
  DEFAULT_SEARCH_FILTERS,
  type FormFilters,
} from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import { PendingOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PendingOffersTables'
import { PublishedOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PublishedOffersTables'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import { CreationMode, OfferStatus } from '@/apiClient/v1'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { ArchivedOffersTables } from './ArchivedOffersTables'
import { IndividualOfferTable } from './IndividualOfferTable'

const renderTable = (
  offerStatus: OfferStatus,
  searchFilters: FormFilters = DEFAULT_SEARCH_FILTERS
) =>
  renderWithProviders(
    <IndividualOfferTable
      nameOrEan={null}
      label="Offers"
      isThing
      offerStatus={offerStatus}
      searchButtonId="id"
      searchFilters={searchFilters}
      sortType="sort_desc"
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
    const listOffers = vi.spyOn(api, 'listThingOffers').mockResolvedValueOnce(
      listThingOffersResponseModel({
        offers: [thingOfferResponseModel({ id: 1, name: 'First offer' })],
        nextCursor: 'next-page',
      })
    )

    const { container } = renderTable(OfferStatus.ACTIVE)

    expect(listOffers).toHaveBeenCalled()
    expect(
      await screen.findByRole('link', { name: 'First offer' })
    ).toBeInTheDocument()

    expect(await axe(container)).toHaveNoViolations()
  })

  it('applies filters to each page and stops when the response has no next cursor', async () => {
    const listOffers = vi
      .spyOn(api, 'listThingOffers')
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

    renderTable(OfferStatus.ACTIVE, {
      ...DEFAULT_SEARCH_FILTERS,
      digital: true,
      manual: true,
    })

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
    expect(listOffers).toHaveBeenNthCalledWith(1, {
      query: {
        cursor: null,
        limit: 3,
        orderByDesc: true,
        isDigital: true,
        creationMode: CreationMode.MANUAL,
        status: 'ACTIVE',
        venueId: 1,
      },
    })
    expect(listOffers).toHaveBeenNthCalledWith(2, {
      query: {
        cursor: 'next-page',
        limit: 10,
        orderByDesc: true,
        isDigital: true,
        creationMode: CreationMode.MANUAL,
        status: 'ACTIVE',
        venueId: 1,
      },
    })
  })

  it('does not render a table when there are no offers', async () => {
    const listOffers = vi.spyOn(api, 'listThingOffers').mockResolvedValueOnce(
      listThingOffersResponseModel({
        offers: [],
        nextCursor: undefined,
        total: 0,
      })
    )

    renderTable(OfferStatus.ACTIVE)

    await waitFor(() =>
      expect(listOffers).toHaveBeenCalledWith({
        query: {
          cursor: null,
          limit: 3,
          orderByDesc: true,
          status: 'ACTIVE',
          venueId: 1,
        },
      })
    )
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
    it('queries all archived sub-statuses and shows the empty message', async () => {
      const listOffers = vi
        .spyOn(api, 'listThingOffers')
        .mockResolvedValue(emptyResponse)

      renderWithProviders(
        <ArchivedOffersTables
          nameOrEan={null}
          isThing
          counts={counts}
          searchButtonId="id"
          sortType="sort_desc"
          searchFilters={DEFAULT_SEARCH_FILTERS}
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
        await screen.findByText("Aucune offre archivée pour l'instant")
      ).toBeInTheDocument()
      expect(listOffers).toHaveBeenCalledTimes(3)
      await waitFor(() => {
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.EXPIRED,
            cursor: null,
            limit: 3,
            orderByDesc: true,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.INACTIVE,
            cursor: null,
            limit: 3,
            orderByDesc: true,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.REJECTED,
            cursor: null,
            limit: 3,
            orderByDesc: true,
          },
        })
      })
    })
  })

  describe('PendingOffersTables', () => {
    afterEach(() => vi.restoreAllMocks())

    it('queries event offers by pending sub-status and shows the empty message', async () => {
      const listOffers = vi
        .spyOn(api, 'listEventOffers')
        .mockResolvedValue(emptyResponse)

      renderWithProviders(
        <PendingOffersTables
          nameOrEan={null}
          isThing={false}
          counts={counts}
          searchButtonId="id"
          sortType="sort_desc"
          searchFilters={DEFAULT_SEARCH_FILTERS}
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
            orderByDesc: true,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.DRAFT,
            cursor: null,
            limit: 3,
            orderByDesc: true,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.PENDING,
            cursor: null,
            limit: 3,
            orderByDesc: true,
          },
        })
      })
    })
  })

  describe('PublishedOffersTables', () => {
    afterEach(() => vi.restoreAllMocks())

    it('queries thing offers by published sub-status and shows the empty message', async () => {
      const listOffers = vi
        .spyOn(api, 'listThingOffers')
        .mockResolvedValue(emptyResponse)

      renderWithProviders(
        <PublishedOffersTables
          nameOrEan={null}
          isThing
          counts={counts}
          searchButtonId="id"
          sortType="sort_desc"
          searchFilters={DEFAULT_SEARCH_FILTERS}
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
        await screen.findByText("Aucune offre publiée pour l'instant")
      ).toBeInTheDocument()
      await waitFor(() => {
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.SOLD_OUT,
            cursor: null,
            limit: 3,
            orderByDesc: true,
          },
        })
        expect(listOffers).toHaveBeenCalledWith({
          query: {
            venueId: 17,
            status: OfferStatus.ACTIVE,
            cursor: null,
            limit: 3,
            orderByDesc: true,
          },
        })
      })
    })
  })
})
