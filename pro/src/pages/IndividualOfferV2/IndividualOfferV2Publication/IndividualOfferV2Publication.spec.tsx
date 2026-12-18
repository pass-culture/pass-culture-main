import { screen, waitFor } from '@testing-library/react'
import { type UserEvent, userEvent } from '@testing-library/user-event'
import { addDays, format } from 'date-fns'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import {
  ApiError,
  type ApiRequestOptions,
  type ApiResult,
} from '@/apiClient/compat'
import { SimplifiedBankAccountStatus, StocksOrderedBy } from '@/apiClient/v1'
import { IndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import { FORMAT_ISO_DATE_ONLY } from '@/commons/utils/date'
import {
  getIndividualOfferFactory,
  getOfferVenueFactory,
  getStocksResponseFactory,
  individualOfferContextValuesFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { SnackBarContainer } from '@/components/SnackBarContainer/SnackBarContainer'

import { Component as IndividualOfferV2Publication } from './IndividualOfferV2Publication'

const OFFER_ID = 12
const VENUE_ID = 1
const REDIRECT_DIALOG_TITLE = 'Félicitations, vous avez créé votre offre !'

type RenderOptions = {
  isOnboarding?: boolean
  bankAccountStatus?: SimplifiedBankAccountStatus | null
  hasNonFreeOffers?: boolean
}

const renderPublication = ({
  isOnboarding = false,
  bankAccountStatus = SimplifiedBankAccountStatus.VALID,
  hasNonFreeOffers = false,
}: RenderOptions = {}) => {
  const baseUrl = isOnboarding ? '/onboarding' : ''
  const offer = getIndividualOfferFactory({
    id: OFFER_ID,
    venue: getOfferVenueFactory({ id: VENUE_ID }),
  })

  return renderWithProviders(null, {
    initialRouterEntries: [
      `${baseUrl}/offre/individuelle/v2/${OFFER_ID}/creation/publication`,
    ],
    user: sharedCurrentUserFactory(),
    storeOverrides: {
      user: {
        currentUser: sharedCurrentUserFactory(),
        selectedPartnerVenue: makeGetVenueResponseModel({
          id: VENUE_ID,
          bankAccountStatus,
          hasNonFreeOffers,
        }),
      },
    },
    routes: [
      {
        path: `${baseUrl}/offre/individuelle/v2/:offerId/creation/publication`,
        element: (
          <>
            <IndividualOfferContext.Provider
              value={individualOfferContextValuesFactory({ offer })}
            >
              <IndividualOfferV2Publication />
            </IndividualOfferContext.Provider>
            <SnackBarContainer />
          </>
        ),
      },
      {
        path: `${baseUrl}/offre/individuelle/v2/:offerId/creation/recapitulatif`,
        element: <h2>Récapitulatif</h2>,
      },
      {
        path: '/offre/individuelle/v2/:offerId/creation/confirmation',
        element: <h2>Confirmation</h2>,
      },
    ],
  })
}

const clickOnPublish = async (
  isScheduled = false,
  user: UserEvent = userEvent.setup()
) => {
  await user.click(
    screen.getByRole('button', {
      name: isScheduled ? "Programmer l'offre" : "Publier l'offre",
    })
  )
}

describe('<IndividualOfferV2Publication />', () => {
  beforeEach(() => {
    vi.spyOn(api, 'getStocks').mockResolvedValue(
      getStocksResponseFactory({ totalStockCount: 0, stocks: [] })
    )
    vi.spyOn(api, 'patchPublishOffer').mockResolvedValue(
      getIndividualOfferFactory({ id: OFFER_ID, isNonFreeOffer: false })
    )
    vi.spyOn(api, 'getVenue').mockResolvedValue(
      makeGetVenueResponseModel({ id: VENUE_ID })
    )
  })

  it('should have no accessibility violations', async () => {
    const { container } = renderPublication()
    await waitFor(() => expect(api.getStocks).toHaveBeenCalled())

    expect(await axe(container)).toHaveNoViolations()
  })

  it.each([
    { isOnboarding: false, baseUrl: '' },
    { isOnboarding: true, baseUrl: '/onboarding' },
  ])(
    'should navigate to the summary step when clicking on previous step (onboarding: $isOnboarding)',
    async ({ isOnboarding, baseUrl }) => {
      const user = userEvent.setup()
      const { router } = renderPublication({ isOnboarding })

      await user.click(screen.getByRole('button', { name: 'Étape précédente' }))

      expect(router.state.location.pathname).toBe(
        `${baseUrl}/offre/individuelle/v2/${OFFER_ID}/creation/recapitulatif`
      )
      expect(
        screen.getByRole('heading', { name: 'Récapitulatif' })
      ).toBeInTheDocument()
    }
  )

  it('should fetch the next future stock of the offer', async () => {
    renderPublication()

    await waitFor(() => {
      expect(api.getStocks).toHaveBeenCalledWith({
        path: { offer_id: OFFER_ID },
        query: {
          stocks_limit_per_page: 1,
          page: 1,
          order_by_desc: false,
          order_by: StocksOrderedBy.BOOKING_LIMIT_DATETIME,
          only_future_stocks: true,
        },
      })
    })
  })

  it('should publish the offer now, sync the venue and navigate to the confirmation step', async () => {
    const { router } = renderPublication()

    await clickOnPublish()

    expect(
      await screen.findByRole('heading', { name: 'Confirmation' })
    ).toBeInTheDocument()
    expect(api.patchPublishOffer).toHaveBeenCalledWith({
      body: {
        id: OFFER_ID,
        publicationDatetime: undefined,
        bookingAllowedDatetime: undefined,
      },
    })
    expect(api.getVenue).toHaveBeenCalledWith({
      path: { venue_id: VENUE_ID },
    })
    expect(router.state.location.pathname).toBe(
      `/offre/individuelle/v2/${OFFER_ID}/creation/confirmation`
    )
  })

  it('should change the submit label according to the publication mode', async () => {
    const user = userEvent.setup()
    renderPublication()

    expect(
      screen.getByRole('button', { name: "Publier l'offre" })
    ).toBeInTheDocument()

    await user.click(screen.getByLabelText(/Rendre réservable plus tard/))
    expect(
      screen.getByRole('button', { name: "Publier l'offre" })
    ).toBeInTheDocument()

    await user.click(screen.getByLabelText(/Publier plus tard/))
    expect(
      screen.getByRole('button', { name: "Programmer l'offre" })
    ).toBeInTheDocument()

    await user.click(screen.getByLabelText(/Publier maintenant/))
    expect(
      screen.getByRole('button', { name: "Publier l'offre" })
    ).toBeInTheDocument()
  })

  it('should publish the offer later with the serialized publication datetime', async () => {
    // Mock current date to avoid DST issues
    vi.setSystemTime(new Date('2024-01-15T12:00:00.000Z'))
    const user = userEvent.setup()
    renderPublication()

    await user.click(screen.getByLabelText(/Publier plus tard/))
    const publicationDate = format(addDays(new Date(), 1), FORMAT_ISO_DATE_ONLY)
    await user.type(screen.getByLabelText('Date *'), publicationDate)
    await user.selectOptions(screen.getByLabelText(/Heure/), '11:00')
    await clickOnPublish(true, user)

    expect(
      await screen.findByRole('heading', { name: 'Confirmation' })
    ).toBeInTheDocument()
    expect(api.patchPublishOffer).toHaveBeenCalledWith({
      body: {
        id: OFFER_ID,
        publicationDatetime: `${publicationDate}T10:00:00Z`,
        bookingAllowedDatetime: undefined,
      },
    })

    vi.useRealTimers()
  })

  it('should make the offer bookable later with the serialized booking allowed datetime', async () => {
    // Mock current date to avoid DST issues
    vi.setSystemTime(new Date('2024-01-15T12:00:00.000Z'))
    const user = userEvent.setup()
    renderPublication()

    await user.click(screen.getByLabelText(/Rendre réservable plus tard/))
    const bookingAllowedDate = format(
      addDays(new Date(), 1),
      FORMAT_ISO_DATE_ONLY
    )
    await user.type(screen.getByLabelText('Date *'), bookingAllowedDate)
    await user.selectOptions(screen.getByLabelText(/Heure/), '11:00')
    await clickOnPublish(false, user)

    expect(
      await screen.findByRole('heading', { name: 'Confirmation' })
    ).toBeInTheDocument()
    expect(api.patchPublishOffer).toHaveBeenCalledWith({
      body: {
        id: OFFER_ID,
        publicationDatetime: undefined,
        bookingAllowedDatetime: `${bookingAllowedDate}T10:00:00Z`,
      },
    })

    vi.useRealTimers()
  })

  it('should not publish the offer when the publication date is missing', async () => {
    const user = userEvent.setup()
    renderPublication()

    await user.click(screen.getByLabelText(/Publier plus tard/))
    await clickOnPublish(true, user)

    expect(
      await screen.findByText('Veuillez sélectionner une date de publication')
    ).toBeInTheDocument()
    expect(api.patchPublishOffer).not.toHaveBeenCalled()
  })

  it('should display an error notification when publication fails', async () => {
    vi.spyOn(api, 'patchPublishOffer').mockRejectedValue(
      new ApiError(
        {} as ApiRequestOptions,
        { status: 400, body: {} } as ApiResult,
        ''
      )
    )
    renderPublication()

    await clickOnPublish()

    expect(
      (
        await screen.findAllByText(
          'Une erreur s’est produite, veuillez réessayer'
        )
      ).length
    ).toBeGreaterThan(0)
    expect(
      screen.queryByRole('heading', { name: 'Confirmation' })
    ).not.toBeInTheDocument()
  })

  it('should display the bank account dialog when the offer is non-free and the venue has no bank account nor non-free offers', async () => {
    vi.spyOn(api, 'patchPublishOffer').mockResolvedValue(
      getIndividualOfferFactory({ id: OFFER_ID, isNonFreeOffer: true })
    )
    renderPublication({ bankAccountStatus: null, hasNonFreeOffers: false })

    await clickOnPublish()

    expect(await screen.findByText(REDIRECT_DIALOG_TITLE)).toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: 'Confirmation' })
    ).not.toBeInTheDocument()
  })

  it.each([
    {
      case: 'the offer is free',
      isNonFreeOffer: false,
      bankAccountStatus: null,
      hasNonFreeOffers: false,
    },
    {
      case: 'the venue already has a bank account',
      isNonFreeOffer: true,
      bankAccountStatus: SimplifiedBankAccountStatus.VALID,
      hasNonFreeOffers: false,
    },
    {
      case: 'the venue already has non-free offers',
      isNonFreeOffer: true,
      bankAccountStatus: null,
      hasNonFreeOffers: true,
    },
  ])(
    'should not display the bank account dialog when $case',
    async ({ isNonFreeOffer, bankAccountStatus, hasNonFreeOffers }) => {
      vi.spyOn(api, 'patchPublishOffer').mockResolvedValue(
        getIndividualOfferFactory({ id: OFFER_ID, isNonFreeOffer })
      )
      renderPublication({ bankAccountStatus, hasNonFreeOffers })

      await clickOnPublish()

      expect(
        await screen.findByRole('heading', { name: 'Confirmation' })
      ).toBeInTheDocument()
      expect(screen.queryByText(REDIRECT_DIALOG_TITLE)).not.toBeInTheDocument()
    }
  )

  it('should always display the bank account dialog during onboarding', async () => {
    vi.spyOn(api, 'patchPublishOffer').mockResolvedValue(
      getIndividualOfferFactory({ id: OFFER_ID, isNonFreeOffer: false })
    )
    renderPublication({ isOnboarding: true })

    await clickOnPublish()

    expect(await screen.findByText(REDIRECT_DIALOG_TITLE)).toBeInTheDocument()
  })
})
