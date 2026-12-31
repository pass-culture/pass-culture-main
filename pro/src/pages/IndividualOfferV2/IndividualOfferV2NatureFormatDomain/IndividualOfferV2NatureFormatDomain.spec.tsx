import { screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import { FieldEnum, FormatEnum, NatureEnum, OfferStatus } from '@/apiClient/v1'
import { listSelector } from '@/commons/store/snackBar/selectors'
import {
  getIndividualOfferFactory,
  getOfferStockFactory,
  getStocksResponseFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { IndividualOfferV2 } from '../IndividualOfferV2'
import { Component as IndividualOfferV2Description } from '../IndividualOfferV2Description/IndividualOfferV2Description'
import { Component as IndividualOfferV2TarifModalites } from '../IndividualOfferV2TarifModalites/IndividualOfferV2TarifModalites'
import { Component as IndividualOfferV2NatureFormatDomain } from './IndividualOfferV2NatureFormatDomain'

const natures = [
  {
    formats: [
      { format: FormatEnum.DVD_BLU_RAY, label: 'DVD ou Blu-ray', domains: [] },
    ],
    label: 'Événement',
    nature: NatureEnum.EVENEMENT,
  },
  {
    formats: [
      { format: FormatEnum.LIVRE_PAPIER, label: 'Livre', domains: [] },
      { format: FormatEnum.CD, label: 'CD', domains: [] },
    ],
    label: 'Bien culturel',
    nature: NatureEnum.BIEN,
  },
]

const renderIndividualOfferV2NatureFormatDomain = (nfd?: {
  nature: NatureEnum
  format: FormatEnum
}) =>
  renderWithProviders(null, {
    storeOverrides: {
      nfd,
      user: {
        currentUser: sharedCurrentUserFactory(),
        selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }),
      },
    },
    initialRouterEntries: [
      '/offre/individuelle/v2/creation/nature-format-domaine',
    ],
    routes: [
      { path: '/accueil', element: <h2>Accueil</h2> },
      {
        path: '/offre/individuelle/v2/creation',
        element: <IndividualOfferV2 />,
        children: [
          {
            path: 'nature-format-domaine',
            element: <IndividualOfferV2NatureFormatDomain />,
          },
          { path: 'description', element: <h2>Description</h2> },
        ],
      },
    ],
  })

describe('<IndividualOfferV2NatureFormatDomain />', () => {
  beforeEach(() => {
    vi.spyOn(api, 'getNatureFormatDomain').mockResolvedValue(natures)
  })

  it('should have no accessibility violations', async () => {
    const { container } = renderIndividualOfferV2NatureFormatDomain()
    await screen.findByRole('heading', { name: 'Nature et format' })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display a loading indicator while nature and format data is loading', () => {
    vi.spyOn(api, 'getNatureFormatDomain').mockImplementation(
      () => new Promise(() => {})
    )
    vi.spyOn(api, 'getCategories').mockImplementation(
      () => new Promise(() => {})
    )

    renderIndividualOfferV2NatureFormatDomain()

    expect(screen.getByRole('status')).toHaveTextContent('Chargement en cours')
  })

  it('should display formats for the selected nature', async () => {
    const user = userEvent.setup()

    renderIndividualOfferV2NatureFormatDomain()

    expect(
      await screen.findByRole('group', { name: 'Sélectionnez la nature' })
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('group', { name: 'Sélectionnez le format' })
    ).not.toBeInTheDocument()

    await user.click(screen.getByRole('radio', { name: 'Bien culturel' }))

    expect(
      screen.getByRole('group', { name: 'Sélectionnez le format' })
    ).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: 'Livre' })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: 'CD' })).toBeInTheDocument()
    await user.click(screen.getByRole('radio', { name: 'Livre' }))
    expect(screen.getByRole('radio', { name: 'Livre' })).toBeChecked()

    await user.click(screen.getByRole('radio', { name: 'Événement' }))

    expect(
      screen.getByRole('radio', { name: 'DVD ou Blu-ray' })
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('radio', { name: 'Livre' })
    ).not.toBeInTheDocument()
  })

  it('should navigate to the home page when cancelling', async () => {
    const user = userEvent.setup()
    const { router } = renderIndividualOfferV2NatureFormatDomain()

    await user.click(
      await screen.findByRole('link', { name: 'Annuler et quitter' })
    )

    expect(router.state.location.pathname).toBe('/accueil')
  })

  it('should navigate to the description step when submitting', async () => {
    const user = userEvent.setup()
    const { router, store } = renderIndividualOfferV2NatureFormatDomain()

    await user.click(
      await screen.findByRole('radio', { name: 'Bien culturel' })
    )
    await user.click(screen.getByRole('radio', { name: 'Livre' }))

    await user.click(screen.getByRole('button', { name: 'Étape suivante' }))

    expect(router.state.location.pathname).toBe(
      '/offre/individuelle/v2/creation/description'
    )
    expect(store.getState().nfd).toEqual({
      nature: NatureEnum.BIEN,
      format: FormatEnum.LIVRE_PAPIER,
    })
  })

  it('should show an error when submitting without a nature', async () => {
    const user = userEvent.setup()
    const { router } = renderIndividualOfferV2NatureFormatDomain()

    await user.click(
      await screen.findByRole('button', { name: 'Étape suivante' })
    )

    expect(
      await screen.findByText('Veuillez sélectionner une nature')
    ).toBeInTheDocument()
    expect(router.state.location.pathname).toBe(
      '/offre/individuelle/v2/creation/nature-format-domaine'
    )
  })

  it('should show an error when submitting without a format and clear it after selecting one', async () => {
    const user = userEvent.setup()
    renderIndividualOfferV2NatureFormatDomain()

    await user.click(
      await screen.findByRole('radio', { name: 'Bien culturel' })
    )
    await user.click(screen.getByRole('button', { name: 'Étape suivante' }))

    expect(
      await screen.findByText('Veuillez sélectionner un format')
    ).toBeInTheDocument()

    await user.click(screen.getByRole('radio', { name: 'Livre' }))

    expect(
      screen.queryByText('Veuillez sélectionner un format')
    ).not.toBeInTheDocument()
  })

  it('should require a new format after changing nature', async () => {
    const user = userEvent.setup()
    const { router, store } = renderIndividualOfferV2NatureFormatDomain()

    await user.click(
      await screen.findByRole('radio', { name: 'Bien culturel' })
    )
    await user.click(screen.getByRole('radio', { name: 'Livre' }))
    await user.click(screen.getByRole('radio', { name: 'Événement' }))

    expect(screen.getByRole('radio', { name: 'Événement' })).toBeChecked()
    expect(
      screen.getByRole('radio', { name: 'Bien culturel' })
    ).not.toBeChecked()
    expect(
      screen.getByRole('radio', { name: 'DVD ou Blu-ray' })
    ).not.toBeChecked()

    await user.click(screen.getByRole('button', { name: 'Étape suivante' }))

    expect(
      await screen.findByText('Veuillez sélectionner un format')
    ).toBeInTheDocument()
    expect(router.state.location.pathname).toBe(
      '/offre/individuelle/v2/creation/nature-format-domaine'
    )

    await user.click(screen.getByRole('radio', { name: 'DVD ou Blu-ray' }))
    await user.click(screen.getByRole('button', { name: 'Étape suivante' }))
    expect(router.state.location.pathname).toBe(
      '/offre/individuelle/v2/creation/description'
    )
    expect(store.getState().nfd).toEqual({
      nature: NatureEnum.EVENEMENT,
      format: FormatEnum.DVD_BLU_RAY,
    })
  })

  describe('with an existing offer', () => {
    const offer = getIndividualOfferFactory({
      id: 12,
      status: OfferStatus.DRAFT,
      nature: NatureEnum.BIEN,
      format: FormatEnum.CD,
      capabilities: [FieldEnum.PRICE, FieldEnum.STOCK],
      hasStocks: false,
      thumbUrl: 'https://example.com/image.jpg',
    })

    const renderWithOffer = (step = 'nature-format-domaine') =>
      renderWithProviders(null, {
        storeOverrides: {
          user: {
            currentUser: sharedCurrentUserFactory(),
            selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }),
          },
        },
        initialRouterEntries: [`/offre/individuelle/v2/12/creation/${step}`],
        routes: [
          {
            path: '/offre/individuelle/v2/:offerId/creation',
            element: <IndividualOfferV2 />,
            children: [
              {
                path: 'nature-format-domaine',
                element: <IndividualOfferV2NatureFormatDomain />,
              },
              {
                path: 'description',
                element: <IndividualOfferV2Description />,
              },
              {
                path: 'tarifs-modalites',
                element: <IndividualOfferV2TarifModalites />,
              },
            ],
          },
        ],
      })

    beforeEach(() => {
      vi.spyOn(api, 'getOffer').mockResolvedValue(offer)
      vi.spyOn(api, 'getStocks').mockResolvedValue(
        getStocksResponseFactory({
          stocks: [
            getOfferStockFactory({
              id: 42,
              quantity: 5,
              bookingLimitDatetime: undefined,
            }),
          ],
        })
      )
      vi.spyOn(api, 'deleteDraftOfferStocks').mockResolvedValue(undefined)
      vi.spyOn(api, 'deleteThumbnail').mockResolvedValue(undefined)
      vi.spyOn(api, 'patchOffer').mockResolvedValue({
        ...offer,
        format: FormatEnum.LIVRE_PAPIER,
        capabilities: [FieldEnum.TITLE_BIEN, FieldEnum.PRICE, FieldEnum.STOCK],
        hasStocks: false,
        thumbUrl: null,
        extraData: {},
      })
    })

    it('should preselect the nature and format of the offer', async () => {
      renderWithOffer()

      expect(
        await screen.findByRole('radio', { name: 'Bien culturel' })
      ).toBeChecked()
      expect(screen.getByRole('radio', { name: 'CD' })).toBeChecked()
    })

    it('should navigate to the offer description step when submitting', async () => {
      const user = userEvent.setup()
      const { router } = renderWithOffer()

      await user.click(
        await screen.findByRole('button', { name: 'Étape suivante' })
      )

      expect(router.state.location.pathname).toBe(
        '/offre/individuelle/v2/12/creation/description'
      )
      expect(api.patchOffer).not.toHaveBeenCalled()
      expect(api.deleteDraftOfferStocks).not.toHaveBeenCalled()
      expect(api.deleteThumbnail).not.toHaveBeenCalled()
    })

    it('keeps the draft intact when the user cancels the change', async () => {
      const user = userEvent.setup()
      const { router } = renderWithOffer()

      await user.click(await screen.findByRole('radio', { name: 'Livre' }))
      await user.click(screen.getByRole('button', { name: 'Étape suivante' }))
      await user.click(
        await screen.findByRole('button', { name: 'Ignorer la modification' })
      )

      expect(router.state.location.pathname).toBe(
        '/offre/individuelle/v2/12/creation/nature-format-domaine'
      )
      expect(api.deleteDraftOfferStocks).not.toHaveBeenCalled()
      expect(api.deleteThumbnail).not.toHaveBeenCalled()
      expect(api.patchOffer).not.toHaveBeenCalled()
    })

    it('resets the draft on confirmation, including previously loaded prices and stocks', async () => {
      const user = userEvent.setup()
      const { store } = renderWithOffer('tarifs-modalites')
      const stock = await screen.findByRole('spinbutton', { name: /Stock/ })
      await waitFor(() => expect(stock).toHaveValue(5))
      await user.click(screen.getByRole('link', { name: /Nature et format/ }))
      vi.mocked(api.getStocks).mockClear()
      await user.click(await screen.findByRole('radio', { name: 'Livre' }))
      await user.click(screen.getByRole('button', { name: 'Étape suivante' }))
      await user.click(
        await screen.findByRole('button', {
          name: 'Confirmer la modification',
        })
      )

      const title = await screen.findByLabelText(/Titre du bien/)
      expect(title).toHaveValue(offer.name)
      expect(store.getState().nfd).toEqual({ nature: null, format: null })
      expect(api.getStocks).not.toHaveBeenCalled()
      expect(api.deleteDraftOfferStocks).toHaveBeenCalledWith({
        path: { offer_id: 12 },
      })
      expect(api.deleteThumbnail).toHaveBeenCalledWith({
        path: { offer_id: 12 },
      })
      expect(api.patchOffer).toHaveBeenCalledWith({
        path: { offer_id: 12 },
        body: expect.objectContaining({
          nature: NatureEnum.BIEN,
          format: FormatEnum.LIVRE_PAPIER,
          name: offer.name,
          description: null,
          extraData: { ean: null },
          artistOfferLinks: [],
          bookingEmail: null,
          withdrawalDetails: null,
          externalTicketOfficeUrl: null,
          location: { isVenueLocation: true },
        }),
      })

      vi.mocked(api.getStocks).mockImplementation(() => new Promise(() => {}))
      await user.clear(title)
      await user.type(title, 'Mon livre')
      await user.click(
        screen.getByRole('button', { name: 'Enregistrer et continuer' })
      )
      expect(
        await screen.findByRole('spinbutton', { name: /Stock/ })
      ).toHaveValue(null)
      expect(screen.getByRole('spinbutton', { name: /Prix/ })).toHaveValue(null)
      expect(api.deleteDraftOfferStocks).toHaveBeenCalledTimes(1)
    })

    it('reports a failed reset and stays on the selection step', async () => {
      vi.mocked(api.patchOffer).mockRejectedValue(new Error('PATCH failed'))
      const user = userEvent.setup()
      const { router, store } = renderWithOffer()

      await user.click(await screen.findByRole('radio', { name: 'Livre' }))
      await user.click(screen.getByRole('button', { name: 'Étape suivante' }))
      await user.click(
        await screen.findByRole('button', {
          name: 'Confirmer la modification',
        })
      )

      expect(listSelector(store.getState())[0].description).toMatch(
        /réinitialisation/
      )
      expect(router.state.location.pathname).toBe(
        '/offre/individuelle/v2/12/creation/nature-format-domaine'
      )
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    })
  })

  it('should clear a format shared by the previous and new nature', async () => {
    vi.spyOn(api, 'getNatureFormatDomain').mockResolvedValue([
      {
        ...natures[0],
        formats: [
          ...natures[0].formats,
          { format: FormatEnum.LIVRE_PAPIER, label: 'Livre', domains: [] },
        ],
      },
      natures[1],
    ])
    const user = userEvent.setup()
    renderIndividualOfferV2NatureFormatDomain()

    await user.click(
      await screen.findByRole('radio', { name: 'Bien culturel' })
    )
    await user.click(screen.getByRole('radio', { name: 'Livre' }))
    await user.click(screen.getByRole('radio', { name: 'Événement' }))

    expect(screen.getByRole('radio', { name: 'Événement' })).toBeChecked()
    expect(screen.getByRole('radio', { name: 'Livre' })).not.toBeChecked()
    expect(
      screen.getByRole('radio', { name: 'DVD ou Blu-ray' })
    ).not.toBeChecked()

    await user.click(screen.getByRole('button', { name: 'Étape suivante' }))
    expect(
      await screen.findByText('Veuillez sélectionner un format')
    ).toBeInTheDocument()
  })
})
