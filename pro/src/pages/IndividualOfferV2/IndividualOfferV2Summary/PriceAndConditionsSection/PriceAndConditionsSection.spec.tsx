import { screen } from '@testing-library/react'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import {
  FieldEnum,
  type GetIndividualOfferResponseModelV2,
} from '@/apiClient/v1'
import * as useIsCaledonian from '@/commons/hooks/useIsCaledonian'
import * as useSnackBar from '@/commons/hooks/useSnackBar'
import {
  getIndividualOfferFactory,
  getOfferStockFactory,
  priceCategoryFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { PriceAndConditionsSection } from './PriceAndConditionsSection'

const ALL_CAPABILITIES = [
  FieldEnum.PRICE,
  FieldEnum.STOCK,
  FieldEnum.BOOKING_LIMIT,
  FieldEnum.COMPLEMENTARY_INFO,
  FieldEnum.NO_CREDIT_LINK,
  FieldEnum.EMAIL_NOTIFICATION,
]

const makeOffer = (
  overrides: Partial<GetIndividualOfferResponseModelV2> = {}
) =>
  getIndividualOfferFactory({
    id: 12,
    isEvent: false,
    priceCategories: [
      priceCategoryFactory({ id: 1, label: 'Tarif unique', price: 20 }),
    ],
    withdrawalDetails: 'À retirer en caisse',
    externalTicketOfficeUrl: 'https://billetterie.example.com',
    bookingEmail: 'resa@example.com',
    ...overrides,
  })

const renderSection = (
  offer: GetIndividualOfferResponseModelV2,
  {
    capabilities = ALL_CAPABILITIES,
    url = '/offre/individuelle/v2/12/creation/recapitulatif',
  }: { capabilities?: FieldEnum[]; url?: string } = {}
) =>
  renderWithProviders(
    <PriceAndConditionsSection offer={offer} capabilities={capabilities} />,
    { initialRouterEntries: [url] }
  )

const getValue = (title: string) =>
  screen.getByText(`${title} :`).nextElementSibling

describe('<PriceAndConditionsSection />', () => {
  const snackBarError = vi.fn()

  beforeEach(() => {
    vi.spyOn(useSnackBar, 'useSnackBar').mockReturnValue({
      success: vi.fn(),
      error: snackBarError,
    })
    vi.spyOn(api, 'getStocks').mockResolvedValue({
      stocks: [
        getOfferStockFactory({
          quantity: 1500,
          bookingLimitDatetime: '2030-01-01T00:00:00Z',
        }),
      ],
      totalStockCount: 1,
      editedStockCount: 0,
    })
    vi.spyOn(api, 'getStocksStats').mockResolvedValue({})
  })

  it('should have no accessibility violations', async () => {
    const { container } = renderSection(makeOffer())

    await screen.findByText('Tarifs et stocks')
    expect(await axe(container)).toHaveNoViolations()
  })

  it('displays prices, stocks and practical information of a thing offer', async () => {
    renderSection(makeOffer())

    expect(await screen.findByText('Tarifs et stocks')).toBeInTheDocument()
    expect(getValue('Prix')).toHaveTextContent('20,00 € - Tarif unique')
    expect(getValue('Stock')).toHaveTextContent('1 500')
    expect(getValue('Date limite de réservation')).toHaveTextContent('Oui')
    expect(getValue('Informations complémentaires')).toHaveTextContent(
      'À retirer en caisse'
    )
    expect(
      getValue("Lien de réservation externe en l'absence de crédit")
    ).toHaveTextContent('https://billetterie.example.com')
    expect(
      getValue('Email auquel envoyer les notifications')
    ).toHaveTextContent('resa@example.com')
    expect(api.getStocks).toHaveBeenCalledWith({ path: { offer_id: 12 } })
    expect(api.getStocksStats).not.toHaveBeenCalled()
  })

  it('displays the price in F CFP for caledonian venues', async () => {
    vi.spyOn(useIsCaledonian, 'useIsCaledonian').mockReturnValue(true)
    renderSection(makeOffer())

    await screen.findByText('Tarifs et stocks')
    expect(getValue('Prix')).toHaveTextContent(/2 385 F/)
  })

  it('displays defaults when the stock has no quantity nor booking limit', async () => {
    vi.spyOn(api, 'getStocks').mockResolvedValue({
      stocks: [
        getOfferStockFactory({
          quantity: undefined,
          bookingLimitDatetime: undefined,
        }),
      ],
      totalStockCount: 1,
      editedStockCount: 0,
    })
    renderSection(makeOffer())

    await screen.findByText('Tarifs et stocks')
    expect(getValue('Stock')).toHaveTextContent('Illimité')
    expect(getValue('Date limite de réservation')).toHaveTextContent('Non')
  })

  it('displays a placeholder for empty optional fields but not for mandatory ones', async () => {
    renderSection(
      makeOffer({
        priceCategories: [],
        withdrawalDetails: null,
        externalTicketOfficeUrl: null,
        bookingEmail: null,
        mandatoryFields: [FieldEnum.PRICE, FieldEnum.EMAIL_NOTIFICATION],
      })
    )

    await screen.findByText('Tarifs et stocks')
    expect(getValue('Prix')).toHaveTextContent(/^$/)
    expect(
      getValue('Email auquel envoyer les notifications')
    ).toHaveTextContent(/^$/)
    expect(getValue('Informations complémentaires')).toHaveTextContent('-')
    expect(
      getValue("Lien de réservation externe en l'absence de crédit")
    ).toHaveTextContent('-')
  })

  it('only displays fields matching the given capabilities', async () => {
    renderSection(makeOffer(), { capabilities: [FieldEnum.PRICE] })

    await screen.findByText('Tarifs et stocks')
    expect(screen.getByText('Prix :')).toBeInTheDocument()
    expect(screen.queryByText('Stock :')).not.toBeInTheDocument()
    expect(
      screen.queryByText('Date limite de réservation :')
    ).not.toBeInTheDocument()
    expect(
      screen.queryByText('Informations complémentaires :')
    ).not.toBeInTheDocument()
  })

  it('displays the offer address without its label, or a placeholder', async () => {
    const { unmount } = renderSection(
      makeOffer({
        location: {
          id: 1,
          banId: '75101_9575_00003',
          city: 'Paris',
          inseeCode: '75056',
          isVenueLocation: false,
          isManualEdition: false,
          label: 'Mon lieu',
          latitude: 48.87,
          longitude: 2.3,
          postalCode: '75001',
          street: '3 Rue de Valois',
          departmentCode: '75',
        },
      })
    )

    await screen.findByText('Tarifs et stocks')
    expect(getValue('Adresse')).toHaveTextContent('3 Rue de Valois 75001 Paris')
    unmount()

    renderSection(makeOffer({ location: null }))
    await screen.findByText('Tarifs et stocks')
    expect(getValue('Adresse')).toHaveTextContent('-')
  })

  it('displays the venue accessibility with a dedicated title', async () => {
    renderSection(makeOffer())

    expect(
      await screen.findByText('Accessibilité de votre structure')
    ).toBeInTheDocument()
    expect(
      screen.queryByText('Modalités d’accessibilité')
    ).not.toBeInTheDocument()
  })

  it('fetches stock stats instead of stocks for an event offer', async () => {
    renderSection(makeOffer({ isEvent: true }))

    await screen.findByText('Tarifs et stocks')
    expect(api.getStocksStats).toHaveBeenCalledWith({ path: { offer_id: 12 } })
    expect(api.getStocks).not.toHaveBeenCalled()
  })

  it('notifies an error when stocks cannot be fetched', async () => {
    vi.spyOn(api, 'getStocks').mockRejectedValue(new Error('API error'))
    renderSection(makeOffer())

    await screen.findByText('Tarifs et stocks')
    expect(snackBarError).toHaveBeenCalledWith(
      'Une erreur est survenue lors de la récupération des informations de votre stock'
    )
  })

  it.each([
    { isOnboarding: false, baseUrl: '' },
    { isOnboarding: true, baseUrl: '/onboarding' },
  ])(
    'links to the tarifs step (onboarding: $isOnboarding)',
    async ({ baseUrl }) => {
      renderSection(makeOffer(), {
        url: `${baseUrl}/offre/individuelle/v2/12/creation/recapitulatif`,
      })

      expect(
        await screen.findByRole('link', {
          name: 'Modifier les tarifs et modalités de l’offre',
        })
      ).toHaveAttribute(
        'href',
        `${baseUrl}/offre/individuelle/v2/12/creation/tarifs-modalites`
      )
    }
  )
})
