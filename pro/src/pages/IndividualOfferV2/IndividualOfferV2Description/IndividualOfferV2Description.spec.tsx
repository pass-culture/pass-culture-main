import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import { FieldEnum, FormatEnum, NatureEnum } from '@/apiClient/v1'
import { routesIndividualOfferV2 } from '@/app/AppRouter/subroutesIndividualOfferV2'
import type { NFDState } from '@/commons/store/nfd/reducer'
import { createStore, rootStore } from '@/commons/store/store'
import { getIndividualOfferFactory } from '@/commons/utils/factories/individualApiFactories'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { IndividualOfferV2 } from '../IndividualOfferV2'
import { Component as IndividualOfferV2Description } from './IndividualOfferV2Description'

vi.mock('@/commons/auth/withUserPermissions', () => ({
  withUserPermissions: (_permissions: unknown, loader: unknown) => loader,
}))

vi.mock('@/commons/hooks/useMusicTypes', () => ({
  useMusicTypes: () => ({ musicTypes: [] }),
}))

const renderIndividualOfferV2Description = (
  selection: NFDState = {
    nature: NatureEnum.BIEN,
    format: FormatEnum.LIVRE_PAPIER,
  },
  capabilities: FieldEnum[] = [FieldEnum.TITLE_BIEN],
  mandatoryFields: FieldEnum[] = [FieldEnum.TITLE]
) => {
  vi.spyOn(api, 'getCapabilities').mockResolvedValue({
    capabilities,
    mandatoryFields,
  })

  vi.spyOn(rootStore, 'getState').mockReturnValue(
    createStore({ nfd: selection }).store.getState()
  )

  return renderWithProviders(null, {
    initialRouterEntries: ['/offre/individuelle/v2/creation/description'],
    routes: [
      {
        path: '/offre/individuelle/v2/creation/description',
        hydrateFallbackElement: <div>Chargement</div>,
        loader: routesIndividualOfferV2.find(
          (route) => route.path === 'creation/description'
        )?.loader,
        element: <IndividualOfferV2Description />,
      },
      {
        path: '/offre/individuelle/v2/creation/nature-format-domaine',
        element: <h1>Nature et format</h1>,
      },
      {
        path: '/offre/individuelle/v2/:offerId/creation/tarifs-modalites',
        element: <h2>Tarifs</h2>,
      },
    ],
    storeOverrides: {
      nfd: selection,
      user: {
        currentUser: sharedCurrentUserFactory(),
        selectedPartnerVenue: makeGetVenueResponseModel({
          id: 1,
        }),
      },
    },
  })
}

describe('<IndividualOfferV2Description />', () => {
  it.each<NFDState>([
    { nature: null, format: null },
    { nature: NatureEnum.BIEN, format: null },
    { nature: null, format: FormatEnum.LIVRE_PAPIER },
  ])(
    'should redirect when nature or format is missing (%o)',
    async (selection) => {
      renderIndividualOfferV2Description(selection)

      expect(
        await screen.findByRole('heading', { name: 'Nature et format' })
      ).toBeInTheDocument()
      expect(screen.queryByLabelText(/Titre du bien/)).not.toBeInTheDocument()
      expect(api.getCapabilities).not.toHaveBeenCalled()
    }
  )

  it('should display the image upload zone when the offer can have an image', async () => {
    renderIndividualOfferV2Description(undefined, [
      FieldEnum.TITLE_BIEN,
      FieldEnum.IMAGE,
    ])

    const input = await screen.findByLabelText('Image')
    expect(input).toHaveAttribute('type', 'file')
    expect(input).not.toHaveAttribute('multiple')
  })

  it('should display the description when nature and format are selected', async () => {
    renderIndividualOfferV2Description()

    expect(await screen.findByLabelText(/Titre du bien/)).toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: 'Nature et format' })
    ).not.toBeInTheDocument()
  })

  it('should have no accessibility violations', async () => {
    const { container } = renderIndividualOfferV2Description()
    await screen.findByLabelText(/Titre du bien/)

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display an error and not save when a mandatory field is empty', async () => {
    vi.spyOn(api, 'createOffer')
    renderIndividualOfferV2Description()

    const titleInput = await screen.findByLabelText(/Titre du bien/)
    await userEvent.click(titleInput)
    await userEvent.tab()

    expect(
      await screen.findByText('Veuillez renseigner un titre')
    ).toBeInTheDocument()

    await userEvent.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    expect(api.createOffer).not.toHaveBeenCalled()
  })

  it('should not show an update message when creating the offer', async () => {
    vi.spyOn(api, 'createOffer').mockResolvedValue(
      getIndividualOfferFactory({ id: 12 })
    )
    const { router } = renderIndividualOfferV2Description()

    await userEvent.type(await screen.findByLabelText(/Titre du bien/), 'Livre')
    await userEvent.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    expect(await screen.findByRole('heading', { name: 'Tarifs' })).toBeVisible()
    expect(router.state.location.state?.successMessage).toBeUndefined()
  })
  it.each(['123', '123456789012a'])(
    'should display the field message for an invalid optional EAN: %s',
    async (ean) => {
      vi.spyOn(api, 'createOffer')
      renderIndividualOfferV2Description(undefined, [
        FieldEnum.TITLE_BIEN,
        FieldEnum.EAN,
      ])

      await userEvent.type(
        await screen.findByLabelText(/Titre du bien/),
        'Livre'
      )
      const eanInput = screen.getByLabelText(/EAN-13/)
      await userEvent.type(eanInput, ean)
      await userEvent.tab()

      expect(
        await screen.findByText("L'EAN doit être composé de 13 chiffres.")
      ).toBeInTheDocument()
      await userEvent.click(
        screen.getByRole('button', { name: 'Enregistrer et continuer' })
      )
      expect(api.createOffer).not.toHaveBeenCalled()

      await userEvent.clear(eanInput)
      await userEvent.type(eanInput, '0123456789012')
      await userEvent.tab()
      expect(
        screen.queryByText("L'EAN doit être composé de 13 chiffres.")
      ).not.toBeInTheDocument()

      await userEvent.clear(eanInput)
      await userEvent.tab()
      expect(
        screen.queryByText("L'EAN doit être composé de 13 chiffres.")
      ).not.toBeInTheDocument()
    }
  )

  it('should display the field message for an empty mandatory EAN', async () => {
    renderIndividualOfferV2Description(
      undefined,
      [FieldEnum.TITLE_BIEN, FieldEnum.EAN],
      [FieldEnum.TITLE, FieldEnum.EAN]
    )

    const eanInput = await screen.findByLabelText(/EAN-13/)
    await userEvent.click(eanInput)
    await userEvent.tab()

    expect(
      await screen.findByText("L'EAN doit être composé de 13 chiffres.")
    ).toBeInTheDocument()
  })

  describe('with an existing offer and a new nature/format', () => {
    const offer = getIndividualOfferFactory({
      id: 12,
      name: 'Ancien livre',
      nature: NatureEnum.BIEN,
      format: FormatEnum.LIVRE_PAPIER,
      capabilities: [FieldEnum.TITLE_BIEN],
      mandatoryFields: [FieldEnum.TITLE],
      hasStocks: true,
    })

    const renderWithOffer = (nfd: NFDState) =>
      renderWithProviders(null, {
        initialRouterEntries: [
          '/offre/individuelle/v2/12/creation/description',
        ],
        routes: [
          {
            path: '/offre/individuelle/v2/:offerId/creation',
            element: <IndividualOfferV2 />,
            children: [
              {
                path: 'description',
                element: <IndividualOfferV2Description />,
              },
              { path: 'tarifs-modalites', element: <h2>Tarifs</h2> },
            ],
          },
        ],
        storeOverrides: {
          nfd,
          user: {
            currentUser: sharedCurrentUserFactory(),
            selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }),
          },
        },
      })

    beforeEach(() => {
      vi.spyOn(api, 'getOffer').mockResolvedValue(offer)
      vi.spyOn(api, 'getNatureFormatDomain').mockResolvedValue([])
      vi.spyOn(api, 'getCapabilities').mockResolvedValue({
        capabilities: [FieldEnum.TITLE_BIEN],
        mandatoryFields: [FieldEnum.TITLE],
      })
      vi.spyOn(api, 'getStocks').mockResolvedValue({
        stocks: [{ id: 1 }, { id: 2 }] as never,
        totalStockCount: 2,
        editedStockCount: 0,
      })
      vi.spyOn(api, 'deleteStocks').mockResolvedValue(undefined as never)
      vi.spyOn(api, 'deleteThumbnail').mockResolvedValue(undefined as never)
      vi.spyOn(api, 'patchOffer').mockResolvedValue({
        ...offer,
        format: FormatEnum.CD,
      })
    })

    it('should display the offer data when nature/format are unchanged', async () => {
      renderWithOffer({ nature: null, format: null })

      expect(await screen.findByLabelText(/Titre du bien/)).toHaveValue(
        'Ancien livre'
      )
    })

    it.each([
      { changeTitle: false, showsMessage: false },
      { changeTitle: true, showsMessage: true },
    ])(
      'shows an update message only when existing details change ($changeTitle)',
      async ({ changeTitle, showsMessage }) => {
        const { router } = renderWithOffer({ nature: null, format: null })
        const titleInput = await screen.findByLabelText(/Titre du bien/)

        if (changeTitle) {
          await userEvent.clear(titleInput)
          await userEvent.type(titleInput, 'Nouveau titre')
        }
        await userEvent.click(
          screen.getByRole('button', { name: 'Enregistrer et continuer' })
        )

        expect(
          await screen.findByRole('heading', { name: 'Tarifs' })
        ).toBeVisible()
        expect(router.state.location.state?.successMessage).toBe(
          showsMessage ? 'Votre offre a bien été modifiée.' : undefined
        )
      }
    )

    it('shows an update message when only the image is removed', async () => {
      vi.mocked(api.getOffer).mockResolvedValue({
        ...offer,
        capabilities: [FieldEnum.TITLE_BIEN, FieldEnum.IMAGE],
        activeMediation: {
          thumbUrl: 'https://example.com/image.jpg',
          authorId: null,
          credit: '',
          alternativeText: '',
        },
      })
      const { router } = renderWithOffer({ nature: null, format: null })

      await userEvent.click(
        await screen.findByRole('button', { name: 'Supprimer' })
      )
      await userEvent.click(
        screen.getByRole('button', { name: 'Enregistrer et continuer' })
      )

      expect(
        await screen.findByRole('heading', { name: 'Tarifs' })
      ).toBeVisible()
      expect(api.deleteThumbnail).toHaveBeenCalledWith({
        path: { offer_id: 12 },
      })
      expect(router.state.location.state?.successMessage).toBe(
        'Votre offre a bien été modifiée.'
      )
    })

    it('should display an empty form and reset the offer on save', async () => {
      const { router, store } = renderWithOffer({
        nature: NatureEnum.BIEN,
        format: FormatEnum.CD,
      })

      const titleInput = await screen.findByLabelText(/Titre du bien/)
      expect(titleInput).toHaveValue('')
      expect(api.getCapabilities).toHaveBeenCalledWith({
        query: { nature: NatureEnum.BIEN, format: FormatEnum.CD },
      })

      await userEvent.type(titleInput, 'Nouveau CD')
      await userEvent.click(
        screen.getByRole('button', { name: 'Enregistrer et continuer' })
      )

      expect(
        await screen.findByRole('heading', { name: 'Tarifs' })
      ).toBeInTheDocument()
      expect(api.deleteStocks).toHaveBeenCalledWith({
        path: { offer_id: 12 },
        body: { ids_to_delete: [1, 2] },
      })
      expect(api.patchOffer).toHaveBeenCalledWith({
        path: { offer_id: 12 },
        body: expect.objectContaining({
          nature: NatureEnum.BIEN,
          format: FormatEnum.CD,
          name: 'Nouveau CD',
          description: null,
          withdrawalType: null,
        }),
      })
      expect(store.getState().nfd).toEqual({ nature: null, format: null })
      expect(router.state.location.state?.successMessage).toBe(
        'Votre offre a bien été modifiée.'
      )
    })
  })
})
