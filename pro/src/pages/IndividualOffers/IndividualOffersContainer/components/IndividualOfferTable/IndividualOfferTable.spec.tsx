import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import * as useSnackBar from 'commons/hooks/useSnackBar'
import {
  getIndividualOfferFactory,
  listThingOffersResponseModel,
  thingOfferResponseModel,
} from 'commons/utils/factories/individualApiFactories'
import { PendingOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PendingOffersTables'
import { PublishedOffersTables } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/PublishedOffersTables'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import { type ListThingOffersResponseModel, OfferStatus } from '@/apiClient/v1'
import { HeadlineOfferContextProvider } from '@/commons/context/HeadlineOfferContext/HeadlineOfferContext'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { ArchivedOffersTables } from './ArchivedOffersTables'
import { IndividualOfferTable } from './IndividualOfferTable'

vi.mock('@/commons/utils/prepareImageForUpload', () => ({
  prepareImageForUpload: vi.fn((file: File) => Promise.resolve(file)),
}))

vi.mock('@/components/ModalImageUpsertOrEdit/ModalImageUpsertOrEdit', () => ({
  ModalImageUpsertOrEdit: ({
    open,
    onImageUpload,
  }: {
    open: boolean
    onImageUpload: (values: {
      imageFile: File
      credit: null
      alternativeText: null
    }) => void
  }) =>
    open ? (
      <button
        type="button"
        onClick={() =>
          onImageUpload({
            imageFile: new File(['image'], 'image.jpg', { type: 'image/jpeg' }),
            credit: null,
            alternativeText: null,
          })
        }
      >
        Confirmer le téléversement
      </button>
    ) : null,
}))

const renderTable = (
  doApiCall: (cursor: string | null) => Promise<ListThingOffersResponseModel>,
  offerStatus: OfferStatus,
  withHeadlineProvider = false,
  isThing = true
) =>
  renderWithProviders(
    withHeadlineProvider ? (
      <HeadlineOfferContextProvider>
        <IndividualOfferTable
          label="Offers"
          isThing={isThing}
          offerStatus={offerStatus}
          doApiCall={doApiCall}
          searchButtonId="id"
        />
      </HeadlineOfferContextProvider>
    ) : (
      <IndividualOfferTable
        label="Offers"
        isThing={isThing}
        offerStatus={offerStatus}
        doApiCall={doApiCall}
        searchButtonId="id"
      />
    ),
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

  it('updates both stars when replacing, removing, and adding a headline across loaded pages', async () => {
    vi.spyOn(api, 'getVenueHeadlineOffer').mockResolvedValue({
      id: 1,
      name: 'First offer',
      venueId: 1,
    })
    const upsert = vi
      .spyOn(api, 'upsertHeadlineOffer')
      .mockImplementation(({ body }) =>
        Promise.resolve({
          id: body.offerId,
          name: body.offerId === 1 ? 'First offer' : 'Second offer',
          venueId: 1,
        })
      )
    const remove = vi.spyOn(api, 'deleteHeadlineOffer').mockResolvedValue()
    const doApiCall = vi.fn((cursor: string | null) =>
      Promise.resolve(
        listThingOffersResponseModel({
          offers: [
            thingOfferResponseModel(
              cursor
                ? {
                    id: 2,
                    name: 'Second offer',
                    thumbUrl: '/second.jpg',
                    isHeadlineOffer: false,
                  }
                : {
                    id: 1,
                    name: 'First offer',
                    thumbUrl: '/first.jpg',
                    isHeadlineOffer: true,
                  }
            ),
          ],
          nextCursor: cursor ? null : 'next-page',
          total: 2,
        })
      )
    )
    const user = userEvent.setup()
    renderTable(doApiCall, OfferStatus.ACTIVE, true)
    await screen.findByRole('link', { name: 'First offer' })
    await user.click(screen.getByRole('button', { name: 'Voir plus' }))
    await screen.findByRole('link', { name: 'Second offer' })
    const first = screen
      .getByRole('link', { name: 'First offer' })
      .closest('tr')
    const second = screen
      .getByRole('link', { name: 'Second offer' })
      .closest('tr')
    if (!first || !second) {
      throw new Error('Offer rows not found')
    }

    await user.click(
      within(second).getByRole('button', { name: /^Mettre à la une/ })
    )
    await user.click(screen.getByRole('button', { name: 'Confirmer' }))
    await waitFor(() => {
      expect(
        within(first).getByRole('button', { name: /^Mettre à la une/ })
      ).toBeInTheDocument()
      expect(
        within(second).getByRole('button', { name: /^Ne plus mettre à la une/ })
      ).toBeInTheDocument()
    })
    expect(upsert).toHaveBeenCalledWith({ body: { offerId: 2 } })

    await user.click(
      within(second).getByRole('button', { name: /^Ne plus mettre à la une/ })
    )
    await waitFor(() =>
      expect(
        within(second).getByRole('button', { name: /^Mettre à la une/ })
      ).toBeInTheDocument()
    )
    expect(remove).toHaveBeenCalledWith({ body: { venueId: 1 } })

    await user.click(
      within(first).getByRole('button', { name: /^Mettre à la une/ })
    )
    await waitFor(() =>
      expect(
        within(first).getByRole('button', { name: /^Ne plus mettre à la une/ })
      ).toBeInTheDocument()
    )
    expect(upsert).toHaveBeenCalledWith({ body: { offerId: 1 } })
    expect(doApiCall).toHaveBeenCalledTimes(2)
  })

  it('updates the star after uploading an image when there is no headline offer', async () => {
    vi.spyOn(api, 'getVenueHeadlineOffer').mockRejectedValue({ status: 404 })
    vi.spyOn(api, 'createThumbnail').mockResolvedValue({
      id: 1,
      url: 'https://example.com/image.jpg',
      alternativeText: null,
    })
    const upsert = vi.spyOn(api, 'upsertHeadlineOffer').mockResolvedValue({
      id: 1,
      name: 'First offer',
      venueId: 1,
    })
    const doApiCall = vi.fn().mockResolvedValue(
      listThingOffersResponseModel({
        offers: [
          thingOfferResponseModel({
            id: 1,
            name: 'First offer',
            thumbUrl: null,
            productId: null,
            isHeadlineOffer: false,
          }),
        ],
        nextCursor: null,
      })
    )
    const user = userEvent.setup()
    renderTable(doApiCall, OfferStatus.ACTIVE, true)
    await screen.findByRole('link', { name: 'First offer' })
    await user.click(screen.getByRole('button', { name: /^Mettre à la une/ }))
    await user.click(screen.getByRole('button', { name: 'Ajouter une image' }))
    await user.click(
      screen.getByRole('button', { name: 'Confirmer le téléversement' })
    )
    expect(
      await screen.findByRole('button', { name: /^Ne plus mettre à la une/ })
    ).toBeInTheDocument()
    expect(screen.getByTestId('thumb-icon')).toHaveAttribute(
      'src',
      'https://example.com/image.jpg'
    )
    expect(upsert).toHaveBeenCalledWith({ body: { offerId: 1 } })
  })

  it('keeps the previous star when replacing the headline fails', async () => {
    vi.spyOn(api, 'getVenueHeadlineOffer').mockResolvedValue({
      id: 1,
      name: 'First offer',
      venueId: 1,
    })
    vi.spyOn(api, 'upsertHeadlineOffer').mockRejectedValue(new Error('Failed'))
    const error = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockReturnValue({
      error,
      success: vi.fn(),
    })
    const doApiCall = vi.fn().mockResolvedValue(
      listThingOffersResponseModel({
        offers: [
          thingOfferResponseModel({
            id: 1,
            name: 'First offer',
            isHeadlineOffer: true,
          }),
          thingOfferResponseModel({
            id: 2,
            name: 'Second offer',
            isHeadlineOffer: false,
            thumbUrl: '/second.jpg',
          }),
        ],
        nextCursor: null,
        total: 2,
      })
    )
    const user = userEvent.setup()
    renderTable(doApiCall, OfferStatus.ACTIVE, true)
    await screen.findByRole('link', { name: 'First offer' })
    await user.click(screen.getByRole('button', { name: /^Mettre à la une/ }))
    await user.click(screen.getByRole('button', { name: 'Confirmer' }))
    await waitFor(() =>
      expect(error).toHaveBeenCalledWith(
        'Une erreur s’est produite lors de l’ajout de votre offre à la une'
      )
    )
    expect(
      screen.getByRole('button', { name: /^Ne plus mettre à la une/ })
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: /^Mettre à la une/ })
    ).toBeInTheDocument()
  })

  it.each(['First offer', 'Second offer'])(
    'should display the uploaded image for %s without losing loaded pages',
    async (name) => {
      const createThumbnail = vi
        .spyOn(api, 'createThumbnail')
        .mockResolvedValue({
          id: 1,
          url: 'https://example.com/image.jpg',
          alternativeText: null,
        })
      const doApiCall = vi.fn((cursor: string | null) =>
        Promise.resolve(
          listThingOffersResponseModel({
            offers: [
              thingOfferResponseModel(
                cursor
                  ? {
                      id: 2,
                      name: 'Second offer',
                      thumbUrl: null,
                      productId: null,
                    }
                  : {
                      id: 1,
                      name: 'First offer',
                      thumbUrl: null,
                      productId: null,
                    }
              ),
            ],
            nextCursor: cursor ? null : 'next-page',
            total: 2,
          })
        )
      )
      const user = userEvent.setup()
      renderTable(doApiCall, OfferStatus.ACTIVE)

      await screen.findByRole('link', { name: 'First offer' })
      await user.click(screen.getByRole('button', { name: 'Voir plus' }))
      await screen.findByRole('link', { name: 'Second offer' })
      const row = screen.getByRole('link', { name }).closest('tr')
      if (!row) {
        throw new Error('Offer row not found')
      }

      await user.click(
        within(row).getByRole('button', { name: /^Mettre à la une/ })
      )
      await user.click(
        screen.getByRole('button', { name: 'Ajouter une image' })
      )
      await user.click(
        screen.getByRole('button', { name: 'Confirmer le téléversement' })
      )

      await waitFor(() =>
        expect(within(row).getByTestId('thumb-icon')).toHaveAttribute(
          'src',
          'https://example.com/image.jpg'
        )
      )
      expect(createThumbnail).toHaveBeenCalledOnce()
      expect(
        screen.getByRole('link', { name: 'First offer' })
      ).toBeInTheDocument()
      expect(
        screen.getByRole('link', { name: 'Second offer' })
      ).toBeInTheDocument()
      expect(doApiCall).toHaveBeenCalledTimes(2)
    }
  )

  it('should report an upload failure without updating the thumbnail', async () => {
    vi.spyOn(api, 'createThumbnail').mockRejectedValueOnce(
      new Error('Upload failed')
    )
    const error = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockReturnValue({
      error,
      success: vi.fn(),
    })
    const doApiCall = vi.fn().mockResolvedValue(
      listThingOffersResponseModel({
        offers: [
          thingOfferResponseModel({
            id: 1,
            name: 'First offer',
            thumbUrl: null,
            productId: null,
          }),
        ],
        nextCursor: null,
      })
    )
    const user = userEvent.setup()
    renderTable(doApiCall, OfferStatus.ACTIVE)

    await screen.findByRole('link', { name: 'First offer' })
    await user.click(screen.getByRole('button', { name: /^Mettre à la une/ }))
    await user.click(screen.getByRole('button', { name: 'Ajouter une image' }))
    await user.click(
      screen.getByRole('button', { name: 'Confirmer le téléversement' })
    )

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith(
        'Une erreur est survenue lors de la sauvegarde de votre image'
      )
    )
    expect(screen.getByTestId('thumb-icon').tagName.toLowerCase()).not.toBe(
      'img'
    )
  })

  it.each([
    ['First offer', 1, OfferStatus.ACTIVE],
    ['Second offer', 2, OfferStatus.ACTIVE],
    ['First offer', 1, OfferStatus.INACTIVE],
    ['Second offer', 2, OfferStatus.INACTIVE],
  ])(
    'should preserve loaded pages after updating %s (id %s, status %s)',
    async (name, id, status) => {
      let removedId: number | undefined
      const patch = vi
        .spyOn(api, 'patchOffersActiveStatus')
        .mockImplementation(({ body }) => {
          removedId = body.ids[0]
          return Promise.resolve()
        })
      const doApiCall = vi.fn((cursor: string | null) => {
        const page =
          cursor === 'last-page'
            ? [{ id: 3, name: 'Third offer' }]
            : cursor === 'next-page'
              ? [{ id: 2, name: 'Second offer' }]
              : [{ id: 1, name: 'First offer' }]
        return Promise.resolve(
          listThingOffersResponseModel({
            offers: page
              .filter((offer) => offer.id !== removedId)
              .map((offer) => thingOfferResponseModel(offer)),
            nextCursor:
              cursor === 'last-page'
                ? null
                : cursor === 'next-page'
                  ? 'last-page'
                  : 'next-page',
            total: removedId ? 2 : 3,
          })
        )
      })
      const user = userEvent.setup()
      renderTable(doApiCall, status)

      await screen.findByRole('link', { name: 'First offer' })
      await user.click(screen.getByRole('button', { name: 'Voir plus' }))
      await screen.findByRole('link', { name: 'Second offer' })
      const row = screen.getByRole('link', { name }).closest('tr')
      if (!row) {
        throw new Error('Offer row not found')
      }
      await user.click(
        within(row).getByRole('button', {
          name: /^Voir les actions de l’offre/,
        })
      )
      await user.click(
        screen.getByRole('menuitem', {
          name:
            status === OfferStatus.ACTIVE
              ? 'Désactiver l’offre'
              : 'Publier l’offre',
        })
      )
      if (status === OfferStatus.ACTIVE) {
        await user.click(
          screen.getByRole('button', { name: 'Désactiver l’offre' })
        )
      }

      await waitFor(() => {
        expect(screen.queryByRole('link', { name })).not.toBeInTheDocument()
        expect(
          screen.getByRole('link', {
            name: id === 1 ? 'Second offer' : 'First offer',
          })
        ).toBeInTheDocument()
      })
      await user.click(screen.getByRole('button', { name: 'Voir plus' }))
      expect(
        await screen.findByRole('link', { name: 'Third offer' })
      ).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Voir plus' })).toBeNull()
      expect(doApiCall).toHaveBeenLastCalledWith('last-page')
      expect(patch).toHaveBeenCalledWith({
        body: { ids: [id], isActive: status === OfferStatus.INACTIVE },
      })
    }
  )

  it('should preserve loaded pages after deleting a draft from a later page', async () => {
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
          ? [
              ...(!deleted
                ? [thingOfferResponseModel({ id: 2, name: 'Second offer' })]
                : []),
              thingOfferResponseModel({ id: 3, name: 'Third offer' }),
            ]
          : [thingOfferResponseModel({ id: 1, name: 'First offer' })],
        nextCursor: cursor ? null : 'next-page',
        total: deleted ? 2 : 3,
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
      screen.getByRole('button', { name: 'Supprimer cette offre' })
    )

    await waitFor(() => {
      expect(
        screen.queryByRole('link', { name: 'Second offer' })
      ).not.toBeInTheDocument()
      expect(
        screen.getByRole('link', { name: 'First offer' })
      ).toBeInTheDocument()
      expect(
        screen.getByRole('link', { name: 'Third offer' })
      ).toBeInTheDocument()
      expect(
        screen.queryByRole('button', { name: 'Voir plus' })
      ).not.toBeInTheDocument()
    })
    expect(deleteDraft).toHaveBeenCalledWith({ body: { ids: [2] } })
    expect(doApiCall).toHaveBeenLastCalledWith('next-page')
  })

  it('should keep the rows mounted and focus the actions button after linking a highlight', async () => {
    const offer = thingOfferResponseModel({ id: 1, name: 'First offer' })
    const doApiCall = vi
      .fn<(cursor: string | null) => Promise<ListThingOffersResponseModel>>()
      .mockResolvedValue(listThingOffersResponseModel({ offers: [offer] }))
    const updatedOffer = getIndividualOfferFactory({
      id: offer.id,
      highlightRequests: [{ id: 1, name: 'Temps fort existant' }],
    })
    vi.spyOn(api, 'getOffer').mockResolvedValue(updatedOffer)
    vi.spyOn(api, 'postHighlightRequestOffer').mockResolvedValue(updatedOffer)
    vi.spyOn(api, 'getVenue').mockResolvedValue(
      makeGetVenueResponseModel({ id: updatedOffer.venue.id })
    )
    vi.spyOn(api, 'getHighlights').mockResolvedValue([
      {
        id: 1,
        name: 'Temps fort existant',
        description: 'Description du temps fort',
        availabilityDatespan: ['2026-12-01', '2027-01-31'],
        highlightDatespan: ['2027-01-01', '2027-01-31'],
        communicationDate: '2026-12-15',
        mediationUrl: '',
      },
    ])
    const user = userEvent.setup()

    renderTable(doApiCall, OfferStatus.ACTIVE, false, false)

    await user.click(
      await screen.findByRole('button', {
        name: /^Voir les actions de l’offre/,
      })
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Lier à un temps fort' })
    )
    await screen.findByRole('checkbox', { name: /Temps fort existant/ })
    await user.click(
      screen.getByRole('button', { name: 'Valider la sélection' })
    )

    await waitFor(() => expect(doApiCall).toHaveBeenCalledTimes(2))
    await waitFor(() =>
      expect(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      ).toHaveFocus()
    )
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
