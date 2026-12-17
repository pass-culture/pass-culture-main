import { screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import * as apiAdresse from '@/apiClient/adresse/apiAdresse'
import { api } from '@/apiClient/api'
import { ApiError } from '@/apiClient/compat'
import {
  FieldEnum,
  type GetIndividualOfferResponseModelV2,
  OfferStatus,
  VenueState,
} from '@/apiClient/v1'
import * as useAnalytics from '@/app/App/analytics/firebase'
import { IndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import {
  getIndividualOfferFactory,
  getOfferStockFactory,
  getStocksResponseFactory,
  individualOfferContextValuesFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { Component as IndividualOfferV2TarifModalites } from './IndividualOfferV2TarifModalites'

const OFFER_ID = 12

const ALL_CAPABILITIES = [
  FieldEnum.PRICE,
  FieldEnum.STOCK,
  FieldEnum.LOCATION,
  FieldEnum.BOOKING_LIMIT,
  FieldEnum.COMPLEMENTARY_INFO,
  FieldEnum.NO_CREDIT_LINK,
  FieldEnum.EMAIL_NOTIFICATION,
]

const renderIndividualOfferV2TarifModalites = async (
  isOnboarding = false,
  stocks = getStocksResponseFactory({
    stocks: [
      getOfferStockFactory({
        quantity: 5,
        bookingLimitDatetime: undefined,
      }),
    ],
  }),
  capabilities: FieldEnum[] = [FieldEnum.STOCK],
  offerOverrides: Partial<GetIndividualOfferResponseModelV2> = {},
  {
    hasPublishedOfferWithSameEan = false,
    isVenueClosed = false,
  }: { hasPublishedOfferWithSameEan?: boolean; isVenueClosed?: boolean } = {}
) => {
  const baseUrl = isOnboarding ? '/onboarding' : ''

  vi.spyOn(api, 'getStocks').mockResolvedValue(stocks)
  const offer = getIndividualOfferFactory({
    id: OFFER_ID,
    capabilities,
    ...offerOverrides,
  })

  const result = renderWithProviders(null, {
    storeOverrides: {
      user: {
        currentUser: sharedCurrentUserFactory(),
        selectedPartnerVenue: makeGetVenueResponseModel({
          id: 1,
          state: isVenueClosed ? VenueState.CLOSED : null,
        }),
      },
    },
    initialRouterEntries: [
      `${baseUrl}/offre/individuelle/v2/${OFFER_ID}/creation/tarifs-modalites`,
    ],
    routes: [
      {
        path: `${baseUrl}/offre/individuelle/v2/:offerId/creation/tarifs-modalites`,
        element: (
          <IndividualOfferContext.Provider
            value={individualOfferContextValuesFactory({
              offer,
              hasPublishedOfferWithSameEan,
            })}
          >
            <IndividualOfferV2TarifModalites />
          </IndividualOfferContext.Provider>
        ),
      },
      {
        path: `${baseUrl}/offre/individuelle/v2/:offerId/creation/description`,
        element: <h2>Description</h2>,
      },
      {
        path: `${baseUrl}/offre/individuelle/v2/:offerId/creation/recapitulatif`,
        element: <h2>Récapitulatif</h2>,
      },
    ],
  })

  const stockInput = await screen.findByRole('spinbutton', { name: /Stock/ })
  await waitFor(() =>
    expect(stockInput).toHaveValue(stocks.stocks[0]?.quantity ?? null)
  )

  return result
}

describe('IndividualOfferV2TarifModalites', () => {
  it('should have no accessibility violations', async () => {
    const { container } = await renderIndividualOfferV2TarifModalites()

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should allow entering a stock quantity', async () => {
    const user = userEvent.setup()
    await renderIndividualOfferV2TarifModalites(
      false,
      getStocksResponseFactory({
        stocks: [
          getOfferStockFactory({
            quantity: 5,
            bookingLimitDatetime: undefined,
          }),
        ],
      })
    )

    const stockInput = screen.getByRole('spinbutton', { name: /Stock/ })

    await user.clear(stockInput)
    await user.type(stockInput, '25')

    expect(stockInput).toHaveValue(25)
  })

  it('does not prefill price when no stock exists', async () => {
    await renderIndividualOfferV2TarifModalites(
      false,
      getStocksResponseFactory({ stocks: [] }),
      [FieldEnum.PRICE, FieldEnum.STOCK]
    )

    expect(screen.getByRole('spinbutton', { name: /Prix/ })).toHaveValue(null)
  })

  it('displays the price error and does not save an invalid form', async () => {
    const user = userEvent.setup()
    const patchOffer = vi.spyOn(api, 'patchOffer')
    await renderIndividualOfferV2TarifModalites(false, undefined, [
      FieldEnum.PRICE,
      FieldEnum.STOCK,
    ])

    const price = screen.getByRole('spinbutton', { name: /Prix/ })
    await user.clear(price)
    await user.type(price, '301')
    await user.tab()
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    expect(
      await screen.findByText('Veuillez renseigner un prix inférieur à 300 €')
    ).toBeInTheDocument()
    expect(patchOffer).not.toHaveBeenCalled()
  })

  it('requires a price when the field is cleared', async () => {
    const user = userEvent.setup()
    await renderIndividualOfferV2TarifModalites(false, undefined, [
      FieldEnum.PRICE,
      FieldEnum.STOCK,
    ])

    await user.clear(screen.getByRole('spinbutton', { name: /Prix/ }))
    await user.tab()

    expect(await screen.findByText('Veuillez renseigner un prix')).toBeVisible()
  })

  it('displays the stock error when leaving the field', async () => {
    const user = userEvent.setup()
    await renderIndividualOfferV2TarifModalites()
    const stock = screen.getByRole('spinbutton', { name: /Stock/ })

    await user.clear(stock)
    await user.type(stock, '0')
    await user.tab()

    expect(
      await screen.findByText('Veuillez indiquer un nombre supérieur à 0')
    ).toBeInTheDocument()
  })

  it('clears the stock error when selecting unlimited', async () => {
    const user = userEvent.setup()
    await renderIndividualOfferV2TarifModalites()
    const stock = screen.getByRole('spinbutton', { name: /Stock/ })
    const message =
      'Veuillez modifier la quantité. Celle-ci ne peut pas être supérieure à 1 million'

    await user.clear(stock)
    await user.type(stock, '1000001')
    await user.tab()
    expect(await screen.findByText(message)).toBeVisible()

    await user.click(screen.getByRole('checkbox', { name: 'Illimité' }))

    await waitFor(() =>
      expect(screen.queryByText(message)).not.toBeInTheDocument()
    )
  })

  it('should show fields according to offer capabilities', async () => {
    await renderIndividualOfferV2TarifModalites()

    expect(screen.getByRole('spinbutton', { name: /Stock/ })).toBeVisible()
    expect(screen.queryByRole('spinbutton', { name: /Prix/ })).toBeNull()
    expect(
      screen.queryByLabelText(
        'Votre offre a-t-elle une date limite de réservation ? *'
      )
    ).toBeNull()
    expect(screen.queryByLabelText(/Informations complémentaires/)).toBeNull()
  })

  it('displays an error when another address has not been selected', async () => {
    const user = userEvent.setup()
    const patchOffer = vi.spyOn(api, 'patchOffer')
    await renderIndividualOfferV2TarifModalites(false, undefined, [
      FieldEnum.STOCK,
      FieldEnum.LOCATION,
    ])

    await user.click(screen.getByRole('radio', { name: 'À une autre adresse' }))
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    expect(
      await screen.findByText(
        'Veuillez sélectionner une adresse parmi les suggestions'
      )
    ).toBeVisible()
    expect(patchOffer).not.toHaveBeenCalled()
  })

  it('displays French errors for missing manual address fields', async () => {
    const user = userEvent.setup()
    await renderIndividualOfferV2TarifModalites(false, undefined, [
      FieldEnum.STOCK,
      FieldEnum.LOCATION,
    ])

    await user.click(screen.getByRole('radio', { name: 'À une autre adresse' }))
    await user.click(
      screen.getByRole('button', {
        name: 'Vous ne trouvez pas votre adresse ?',
      })
    )
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    for (const message of [
      'Veuillez renseigner une adresse postale',
      'Veuillez renseigner un code postal',
      'Veuillez renseigner une ville',
      'Veuillez renseigner les coordonnées GPS',
    ]) {
      expect(await screen.findByText(message)).toBeVisible()
    }
  })

  it('clears the address error after selecting a suggestion and saves it', async () => {
    const user = userEvent.setup()
    vi.spyOn(apiAdresse, 'getDataFromAddress').mockResolvedValue([
      {
        address: '12 rue de Rivoli',
        city: 'Paris',
        id: 'address-id',
        inseeCode: '75056',
        latitude: 48.8566,
        longitude: 2.3522,
        label: '12 rue de Rivoli 75001 Paris',
        postalCode: '75001',
      },
    ])
    const patchOffer = vi
      .spyOn(api, 'patchOffer')
      .mockResolvedValue(getIndividualOfferFactory({ id: OFFER_ID }))
    vi.spyOn(api, 'upsertOfferStocks').mockResolvedValue(
      getStocksResponseFactory({ stocks: [] })
    )
    await renderIndividualOfferV2TarifModalites(false, undefined, [
      FieldEnum.STOCK,
      FieldEnum.LOCATION,
    ])

    await user.click(screen.getByRole('radio', { name: 'À une autre adresse' }))
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )
    expect(
      await screen.findByText(
        'Veuillez sélectionner une adresse parmi les suggestions'
      )
    ).toBeVisible()

    await user.type(
      screen.getByRole('combobox', { name: /Adresse postale/ }),
      '12 rue de Rivoli'
    )
    await user.click(
      await screen.findByRole('option', {
        name: '12 rue de Rivoli 75001 Paris',
      })
    )

    await waitFor(() =>
      expect(
        screen.queryByText(
          'Veuillez sélectionner une adresse parmi les suggestions'
        )
      ).not.toBeInTheDocument()
    )
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )
    await waitFor(() => expect(patchOffer).toHaveBeenCalledOnce())
    const location = vi.mocked(patchOffer).mock.calls[0][0].body.location
    expect(location).toMatchObject({
      isVenueLocation: false,
      street: '12 rue de Rivoli',
      postalCode: '75001',
      city: 'Paris',
    })
    expect(location).not.toHaveProperty('addressAutocomplete')
    expect(location).not.toHaveProperty('coords')
  })

  it('validates and saves a manually entered address', async () => {
    const user = userEvent.setup()
    const patchOffer = vi
      .spyOn(api, 'patchOffer')
      .mockResolvedValue(getIndividualOfferFactory({ id: OFFER_ID }))
    vi.spyOn(api, 'upsertOfferStocks').mockResolvedValue(
      getStocksResponseFactory({ stocks: [] })
    )
    await renderIndividualOfferV2TarifModalites(false, undefined, [
      FieldEnum.STOCK,
      FieldEnum.LOCATION,
    ])

    await user.click(screen.getByRole('radio', { name: 'À une autre adresse' }))
    await user.click(
      screen.getByRole('button', {
        name: 'Vous ne trouvez pas votre adresse ?',
      })
    )
    await user.type(
      screen.getByRole('textbox', { name: /Adresse postale/ }),
      '12 rue de Rivoli'
    )
    await user.type(
      screen.getByRole('textbox', { name: /Code postal/ }),
      '1234'
    )
    await user.type(screen.getByRole('textbox', { name: /Ville/ }), 'Paris')
    await user.type(
      screen.getByRole('textbox', { name: /Coordonnées GPS/ }),
      'invalid'
    )
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    expect(
      await screen.findByText('Veuillez renseigner un code postal valide')
    ).toBeVisible()
    expect(
      await screen.findByText('Veuillez respecter le format attendu')
    ).toBeVisible()
    expect(patchOffer).not.toHaveBeenCalled()

    const postalCode = screen.getByRole('textbox', { name: /Code postal/ })
    const coords = screen.getByRole('textbox', { name: /Coordonnées GPS/ })
    await user.clear(postalCode)
    await user.type(postalCode, '75001')
    await user.clear(coords)
    await user.type(coords, '48.8566, 2.3522')
    await user.tab()
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    await waitFor(() => expect(patchOffer).toHaveBeenCalledOnce())
    const location = vi.mocked(patchOffer).mock.calls[0][0].body.location
    expect(location).toMatchObject({
      isVenueLocation: false,
      isManualEdition: true,
      postalCode: '75001',
      latitude: '48.8566',
      longitude: '2.3522',
    })
    expect(location).not.toHaveProperty('coords')
  })

  it('should display and toggle the booking deadline date field', async () => {
    const user = userEvent.setup()
    await renderIndividualOfferV2TarifModalites(
      false,
      getStocksResponseFactory({
        stocks: [getOfferStockFactory({ bookingLimitDatetime: undefined })],
      }),
      ALL_CAPABILITIES
    )

    expect(screen.queryByTestId('bookingLimitDatetime')).toBeNull()

    await user.click(screen.getByRole('radio', { name: 'Oui' }))
    expect(screen.getByTestId('bookingLimitDatetime')).toBeVisible()

    await user.click(screen.getByRole('radio', { name: 'Non' }))
    expect(screen.queryByTestId('bookingLimitDatetime')).toBeNull()
  })

  it('requires a date when a booking deadline is enabled, but not when disabled', async () => {
    const user = userEvent.setup()
    const stocks = getStocksResponseFactory({
      stocks: [
        getOfferStockFactory({ quantity: 5, bookingLimitDatetime: undefined }),
      ],
    })
    const patchOffer = vi
      .spyOn(api, 'patchOffer')
      .mockResolvedValue(getIndividualOfferFactory({ id: OFFER_ID }))
    const upsertStocks = vi
      .spyOn(api, 'upsertOfferStocks')
      .mockResolvedValue(stocks)
    await renderIndividualOfferV2TarifModalites(false, stocks, [
      FieldEnum.STOCK,
      FieldEnum.BOOKING_LIMIT,
    ])

    await user.click(screen.getByRole('radio', { name: 'Oui' }))
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    expect(
      await screen.findByText('Veuillez sélectionner une date')
    ).toBeVisible()
    expect(patchOffer).not.toHaveBeenCalled()
    expect(upsertStocks).not.toHaveBeenCalled()

    await user.click(screen.getByRole('radio', { name: 'Non' }))
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    await waitFor(() => expect(upsertStocks).toHaveBeenCalledOnce())
    expect(upsertStocks).toHaveBeenCalledWith(
      expect.objectContaining({
        body: expect.objectContaining({
          stocks: [expect.objectContaining({ bookingLimitDatetime: null })],
        }),
      })
    )
  })

  it('submits the selected booking deadline', async () => {
    const user = userEvent.setup()
    const stocks = getStocksResponseFactory({
      stocks: [
        getOfferStockFactory({ quantity: 5, bookingLimitDatetime: undefined }),
      ],
    })
    vi.spyOn(api, 'patchOffer').mockResolvedValue(
      getIndividualOfferFactory({ id: OFFER_ID })
    )
    const upsertStocks = vi
      .spyOn(api, 'upsertOfferStocks')
      .mockResolvedValue(stocks)
    await renderIndividualOfferV2TarifModalites(false, stocks, [
      FieldEnum.STOCK,
      FieldEnum.BOOKING_LIMIT,
    ])

    await user.click(screen.getByRole('radio', { name: 'Oui' }))
    await user.type(screen.getByTestId('bookingLimitDatetime'), '2040-04-25')
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    await waitFor(() => expect(upsertStocks).toHaveBeenCalledOnce())
    expect(upsertStocks).toHaveBeenCalledWith(
      expect.objectContaining({
        body: expect.objectContaining({
          stocks: [
            expect.objectContaining({
              bookingLimitDatetime: '2040-04-25T21:59:59Z',
            }),
          ],
        }),
      })
    )
  })

  it('should show the notification email field and initialize it when notifications are enabled', async () => {
    const user = userEvent.setup()
    await renderIndividualOfferV2TarifModalites(
      false,
      undefined,
      ALL_CAPABILITIES
    )

    const notificationCheckbox = screen.getByRole('checkbox', {
      name: 'Être notifié par email des réservations',
    })

    expect(notificationCheckbox).not.toBeChecked()
    expect(
      screen.queryByRole('textbox', {
        name: 'Email auquel envoyer les notifications',
      })
    ).toBeNull()

    await user.click(notificationCheckbox)

    expect(
      screen.getByRole('textbox', {
        name: 'Email auquel envoyer les notifications',
      })
    ).toHaveValue('john@do.net')

    await user.click(notificationCheckbox)
    expect(
      screen.queryByRole('textbox', {
        name: 'Email auquel envoyer les notifications',
      })
    ).toBeNull()
  })

  it('should submit offer and stock values', async () => {
    const user = userEvent.setup()
    const stocks = getStocksResponseFactory({
      stocks: [
        getOfferStockFactory({
          id: 45,
          price: 10,
          quantity: 5,
          bookingLimitDatetime: undefined,
        }),
      ],
    })
    const offer = getIndividualOfferFactory({
      id: OFFER_ID,
      capabilities: ALL_CAPABILITIES,
      bookingContact: null,
      bookingEmail: null,
      externalTicketOfficeUrl: null,
      location: null,
      withdrawalDetails: null,
    })
    vi.spyOn(api, 'patchOffer').mockResolvedValue(offer)
    vi.spyOn(api, 'upsertOfferStocks').mockResolvedValue(stocks)

    await renderIndividualOfferV2TarifModalites(
      false,
      stocks,
      ALL_CAPABILITIES,
      {
        bookingEmail: null,
        bookingContact: null,
        externalTicketOfficeUrl: null,
        location: null,
        withdrawalDetails: null,
      }
    )

    await user.clear(screen.getByRole('spinbutton', { name: /Stock/ }))
    await user.type(screen.getByRole('spinbutton', { name: /Stock/ }), '25')
    await user.type(
      screen.getByRole('textbox', { name: /Informations complémentaires/ }),
      'Retrait au guichet'
    )
    await user.type(
      screen.getByRole('textbox', { name: /URL de votre site ou billetterie/ }),
      'https://tickets.example.com'
    )

    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    await waitFor(() => expect(api.patchOffer).toHaveBeenCalledOnce())
    expect(api.patchOffer).toHaveBeenCalledWith(
      expect.objectContaining({
        path: { offer_id: OFFER_ID },
        body: expect.objectContaining({
          bookingEmail: null,
          externalTicketOfficeUrl: 'https://tickets.example.com',
          withdrawalDetails: 'Retrait au guichet',
        }),
      })
    )
    const offerPatchBody = vi.mocked(api.patchOffer).mock.calls[0][0].body
    expect(offerPatchBody).not.toHaveProperty('audioDisabilityCompliant')
    expect(offerPatchBody).not.toHaveProperty('mentalDisabilityCompliant')
    expect(offerPatchBody).not.toHaveProperty('motorDisabilityCompliant')
    expect(offerPatchBody).not.toHaveProperty('visualDisabilityCompliant')

    expect(api.upsertOfferStocks).toHaveBeenCalledWith(
      expect.objectContaining({
        path: { offer_id: OFFER_ID },
        body: {
          stocks: [
            {
              id: 45,
              offerId: OFFER_ID,
              price: 10,
              quantity: 25,
              bookingLimitDatetime: null,
            },
          ],
        },
      })
    )
  })

  it('should display an API validation error on the corresponding field', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'patchOffer').mockRejectedValue(
      new ApiError('', 400, 'Bad Request', { quantity: 'Stock invalide' })
    )
    vi.spyOn(api, 'upsertOfferStocks').mockResolvedValue(
      getStocksResponseFactory({ stocks: [] })
    )

    await renderIndividualOfferV2TarifModalites(false, undefined, [
      FieldEnum.STOCK,
    ])
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    expect(await screen.findByText('Stock invalide')).toBeInTheDocument()
    expect(api.upsertOfferStocks).not.toHaveBeenCalled()
  })

  it.each([
    ['priceCategories.0.price', 'Prix invalide', /Prix/],
    ['stocks.0.quantity', 'Stock invalide', /Stock/],
  ])('displays the API error %s on its field', async (field, message, name) => {
    const user = userEvent.setup()
    vi.spyOn(api, 'patchOffer').mockResolvedValue(
      getIndividualOfferFactory({ id: OFFER_ID })
    )
    vi.spyOn(api, 'upsertOfferStocks').mockRejectedValue(
      new ApiError('', 400, 'Bad Request', {
        [field]: [message],
      })
    )
    await renderIndividualOfferV2TarifModalites(false, undefined, [
      FieldEnum.PRICE,
      FieldEnum.STOCK,
    ])

    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )

    expect(await screen.findByText(message)).toBeInTheDocument()
    expect(screen.getByRole('spinbutton', { name })).toHaveAttribute(
      'aria-invalid',
      'true'
    )
  })

  it.each([
    { hasStock: false, changeStock: true, showsMessage: false },
    { hasStock: true, changeStock: false, showsMessage: false },
    { hasStock: true, changeStock: true, showsMessage: true },
  ])(
    'shows an update message only for changes to existing details ($hasStock, $changeStock)',
    async ({ hasStock, changeStock, showsMessage }) => {
      const user = userEvent.setup()
      const stocks = getStocksResponseFactory({
        stocks: hasStock
          ? [
              getOfferStockFactory({
                quantity: 5,
                bookingLimitDatetime: undefined,
              }),
            ]
          : [],
      })
      vi.spyOn(api, 'patchOffer').mockResolvedValue(
        getIndividualOfferFactory({ id: OFFER_ID })
      )
      vi.spyOn(api, 'upsertOfferStocks').mockResolvedValue(stocks)
      const capabilities = hasStock
        ? [FieldEnum.STOCK]
        : [FieldEnum.PRICE, FieldEnum.STOCK]
      const { router } = await renderIndividualOfferV2TarifModalites(
        false,
        stocks,
        capabilities
      )

      if (changeStock) {
        const stockInput = screen.getByRole('spinbutton', { name: /Stock/ })
        await user.clear(stockInput)
        await user.type(stockInput, '25')
      }

      if (!hasStock) {
        await user.type(screen.getByRole('spinbutton', { name: /Prix/ }), '10')
      }

      await user.click(
        screen.getByRole('button', { name: 'Enregistrer et continuer' })
      )
      await waitFor(() =>
        expect(router.state.location.pathname).toContain('/recapitulatif')
      )
      expect(router.state.location.state?.successMessage).toBe(
        showsMessage ? 'Votre offre a bien été modifiée.' : undefined
      )
    }
  )

  it('shows an update message when disabling an existing booking deadline', async () => {
    const user = userEvent.setup()
    const stocks = getStocksResponseFactory({
      stocks: [
        getOfferStockFactory({
          quantity: 5,
          bookingLimitDatetime: '2040-04-25T21:59:59Z',
        }),
      ],
    })
    vi.spyOn(api, 'patchOffer').mockResolvedValue(
      getIndividualOfferFactory({ id: OFFER_ID })
    )
    vi.spyOn(api, 'upsertOfferStocks').mockResolvedValue(stocks)
    const { router } = await renderIndividualOfferV2TarifModalites(
      false,
      stocks,
      [FieldEnum.STOCK, FieldEnum.BOOKING_LIMIT]
    )

    await user.click(screen.getByRole('radio', { name: 'Non' }))
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )
    await waitFor(() =>
      expect(router.state.location.pathname).toContain('/recapitulatif')
    )
    expect(router.state.location.state?.successMessage).toBe(
      'Votre offre a bien été modifiée.'
    )
  })

  it('shows an update message when disabling existing email notifications', async () => {
    const user = userEvent.setup()
    const stocks = getStocksResponseFactory({
      stocks: [
        getOfferStockFactory({
          quantity: 5,
          bookingLimitDatetime: undefined,
        }),
      ],
    })
    vi.spyOn(api, 'patchOffer').mockResolvedValue(
      getIndividualOfferFactory({ id: OFFER_ID })
    )
    vi.spyOn(api, 'upsertOfferStocks').mockResolvedValue(stocks)
    const { router } = await renderIndividualOfferV2TarifModalites(
      false,
      stocks,
      [FieldEnum.STOCK, FieldEnum.EMAIL_NOTIFICATION],
      { bookingEmail: 'contact@example.com' }
    )

    await user.click(
      screen.getByRole('checkbox', {
        name: 'Être notifié par email des réservations',
      })
    )
    await user.click(
      screen.getByRole('button', { name: 'Enregistrer et continuer' })
    )
    await waitFor(() =>
      expect(router.state.location.pathname).toContain('/recapitulatif')
    )
    expect(router.state.location.state?.successMessage).toBe(
      'Votre offre a bien été modifiée.'
    )
  })

  it.each([
    { isOnboarding: false, baseUrl: '' },
    { isOnboarding: true, baseUrl: '/onboarding' },
  ])(
    'should navigate to the description step when clicking on previous step (onboarding: $isOnboarding)',
    async ({ isOnboarding, baseUrl }) => {
      const user = userEvent.setup()
      const { router } =
        await renderIndividualOfferV2TarifModalites(isOnboarding)

      await user.click(screen.getByRole('button', { name: 'Étape précédente' }))

      expect(router.state.location.pathname).toBe(
        `${baseUrl}/offre/individuelle/v2/${OFFER_ID}/creation/description`
      )
      expect(
        screen.getByRole('heading', { name: 'Description' })
      ).toBeInTheDocument()
    }
  )

  it.each([
    { isOnboarding: false, baseUrl: '' },
    { isOnboarding: true, baseUrl: '/onboarding' },
  ])(
    'should navigate to the summary step when submitting (onboarding: $isOnboarding)',
    async ({ isOnboarding, baseUrl }) => {
      const user = userEvent.setup()
      const { router } =
        await renderIndividualOfferV2TarifModalites(isOnboarding)

      await user.click(
        screen.getByRole('button', { name: 'Enregistrer et continuer' })
      )

      expect(router.state.location.pathname).toBe(
        `${baseUrl}/offre/individuelle/v2/${OFFER_ID}/creation/recapitulatif`
      )
    }
  )

  it('should log an event when the limit date is updated', async () => {
    const user = userEvent.setup()
    const mockLogEvent = vi.fn()
    vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
      logEvent: mockLogEvent,
    }))

    await renderIndividualOfferV2TarifModalites(
      false,
      getStocksResponseFactory({
        stocks: [getOfferStockFactory({ bookingLimitDatetime: undefined })],
      }),
      ALL_CAPABILITIES
    )

    await user.click(screen.getByRole('radio', { name: 'Oui' }))

    const bookingLimitInput = screen.getByLabelText(
      /Dernier jour pour réserver/
    )
    await user.type(bookingLimitInput, '2020-12-15')
    await user.tab()

    expect(mockLogEvent).toHaveBeenCalledWith(
      Events.UPDATED_BOOKING_LIMIT_DATE,
      expect.objectContaining({ bookingLimitDatetime: '2020-12-15' })
    )
  })
  describe('disabled fields', () => {
    const DISABLEABLE_CAPABILITIES = [
      FieldEnum.PRICE,
      FieldEnum.STOCK,
      FieldEnum.BOOKING_LIMIT,
      FieldEnum.COMPLEMENTARY_INFO,
      FieldEnum.NO_CREDIT_LINK,
      FieldEnum.EMAIL_NOTIFICATION,
    ]

    const getFields = () => ({
      price: screen.getByRole('spinbutton', { name: /Prix/ }),
      stock: screen.getByRole('spinbutton', { name: /Stock/ }),
      bookingLimitRadios: [
        screen.getByRole('radio', { name: 'Oui' }),
        screen.getByRole('radio', { name: 'Non' }),
      ],
      withdrawalDetails: screen.getByRole('textbox', {
        name: /Informations complémentaires/,
      }),
      externalTicketOfficeUrl: screen.getByRole('textbox', {
        name: /URL de votre site ou billetterie/,
      }),
      notificationCheckbox: screen.getByRole('checkbox', {
        name: 'Être notifié par email des réservations',
      }),
      bookingEmail: screen.getByRole('textbox', {
        name: /Email auquel envoyer les notifications/,
      }),
    })

    const expectDisabled = (element: HTMLElement, isDisabled: boolean) =>
      isDisabled
        ? expect(element).toBeDisabled()
        : expect(element).toBeEnabled()

    it.each([
      {
        description: 'nothing prevents edition',
        offerOverrides: {},
        options: {},
        expected: {
          price: false,
          stock: false,
          bookingLimit: false,
          withdrawalDetails: false,
          externalTicketOfficeUrl: false,
          notification: false,
        },
      },
      {
        description: 'the offer is pending',
        offerOverrides: { status: OfferStatus.PENDING },
        options: {},
        expected: {
          price: true,
          stock: true,
          bookingLimit: true,
          withdrawalDetails: true,
          externalTicketOfficeUrl: true,
          notification: true,
        },
      },
      {
        description: 'the offer is rejected',
        offerOverrides: { status: OfferStatus.REJECTED },
        options: {},
        expected: {
          price: true,
          stock: true,
          bookingLimit: true,
          withdrawalDetails: true,
          externalTicketOfficeUrl: true,
          notification: true,
        },
      },
      {
        description: 'the venue is closed',
        offerOverrides: {},
        options: { isVenueClosed: true },
        expected: {
          price: true,
          stock: true,
          bookingLimit: true,
          withdrawalDetails: true,
          externalTicketOfficeUrl: true,
          notification: true,
        },
      },
      {
        description: 'another published offer shares the same EAN',
        offerOverrides: {},
        options: { hasPublishedOfferWithSameEan: true },
        expected: {
          price: true,
          stock: true,
          bookingLimit: true,
          withdrawalDetails: false,
          externalTicketOfficeUrl: false,
          notification: false,
        },
      },
      {
        description: 'the offer is synchronized (non Allociné)',
        offerOverrides: { lastProvider: { name: 'SomeOtherProvider' } },
        options: {},
        expected: {
          price: true,
          stock: false,
          bookingLimit: true,
          withdrawalDetails: true,
          externalTicketOfficeUrl: false,
          notification: true,
        },
      },
      {
        description: 'the offer is synchronized via Allociné',
        offerOverrides: { lastProvider: { name: 'Allociné' } },
        options: {},
        expected: {
          price: false,
          stock: false,
          bookingLimit: false,
          withdrawalDetails: false,
          externalTicketOfficeUrl: false,
          notification: true,
        },
      },
    ])(
      'should disable the expected fields when $description',
      async ({ offerOverrides, options, expected }) => {
        await renderIndividualOfferV2TarifModalites(
          false,
          undefined,
          DISABLEABLE_CAPABILITIES,
          { bookingEmail: 'contact@example.com', ...offerOverrides },
          options
        )

        const fields = getFields()
        expectDisabled(fields.price, expected.price)
        expectDisabled(fields.stock, expected.stock)
        for (const radio of fields.bookingLimitRadios) {
          expectDisabled(radio, expected.bookingLimit)
        }
        expectDisabled(fields.withdrawalDetails, expected.withdrawalDetails)
        expectDisabled(
          fields.externalTicketOfficeUrl,
          expected.externalTicketOfficeUrl
        )
        expectDisabled(fields.notificationCheckbox, expected.notification)
        expectDisabled(fields.bookingEmail, expected.notification)
      }
    )

    it('should allow editing the quantity when the offer is synchronized (non Allociné)', async () => {
      const user = userEvent.setup()
      await renderIndividualOfferV2TarifModalites(
        false,
        undefined,
        DISABLEABLE_CAPABILITIES,
        { lastProvider: { name: 'SomeOtherProvider' } }
      )

      const stockInput = screen.getByRole('spinbutton', { name: /Stock/ })
      await user.clear(stockInput)
      await user.type(stockInput, '9')

      expect(stockInput).toHaveValue(9)
    })
  })
})
