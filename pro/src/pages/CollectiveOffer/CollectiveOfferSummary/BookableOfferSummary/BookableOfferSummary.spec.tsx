import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { api } from '@/apiClient/api'
import {
  CollectiveLocationType,
  CollectiveOfferAllowedAction,
  CollectiveOfferDisplayedStatus,
  VenueState,
} from '@/apiClient/v1'
import * as useAnalytics from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import * as useSnackBar from '@/commons/hooks/useSnackBar'
import {
  getCollectiveOfferFactory,
  getCollectiveOfferVenueFactory,
} from '@/commons/utils/factories/collectiveApiFactories'
import { sharedCurrentUserFactory } from '@/commons/utils/factories/storeFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import {
  type RenderWithProvidersOptions,
  renderWithProviders,
} from '@/commons/utils/renderWithProviders'

import {
  BookableOfferSummary,
  type BookableOfferSummaryProps,
} from './BookableOfferSummary'

vi.mock('@/apiClient/api', () => ({
  api: {
    patchCollectiveOffersArchive: vi.fn(),
    cancelCollectiveOfferBooking: vi.fn(),
  },
}))

const renderBookableOfferSummary = (
  props: BookableOfferSummaryProps,
  options?: RenderWithProvidersOptions
) =>
  renderWithProviders(<BookableOfferSummary {...props} />, {
    storeOverrides: {
      user: {
        currentUser: sharedCurrentUserFactory(),
        selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }),
      },
    },
    ...options,
  })

describe('BookableOfferSummary', () => {
  const snackBarError = vi.fn()
  const snackBarSuccess = vi.fn()
  let props: BookableOfferSummaryProps
  const mockLogEvent = vi.fn()

  beforeEach(async () => {
    const snackBarsImport = (await vi.importActual(
      '@/commons/hooks/useSnackBar'
    )) as ReturnType<typeof useSnackBar.useSnackBar>
    vi.spyOn(useSnackBar, 'useSnackBar').mockImplementation(() => ({
      ...snackBarsImport,
      error: snackBarError,
      success: snackBarSuccess,
    }))

    const offer = getCollectiveOfferFactory({
      name: 'Test Offer',
      venue: getCollectiveOfferVenueFactory({
        publicName: 'Test Venue',
        departementCode: '75',
      }),
      collectiveStock: {
        id: 1,
        numberOfTickets: 50,
        numberOfTeachers: 5,
        price: 1000,
        servicePrice: 1000,
        collectiveAdditionalFees: [],
        startDatetime: '2023-12-21T10:00:00Z',
        endDatetime: '2023-12-21T10:00:00Z',
        bookingLimitDatetime: '2023-12-31T22:59:59Z',
        priceDetail: 'detail',
      },
      allowedActions: [
        CollectiveOfferAllowedAction.CAN_EDIT_DETAILS,
        CollectiveOfferAllowedAction.CAN_DUPLICATE,
        CollectiveOfferAllowedAction.CAN_ARCHIVE,
        CollectiveOfferAllowedAction.CAN_CANCEL,
      ],
      displayedStatus: CollectiveOfferDisplayedStatus.PUBLISHED,
    })
    props = { offer }
  })

  describe('offer details', () => {
    it('should render without accessibility violations', async () => {
      const { container } = renderBookableOfferSummary(props)

      expect(await axe(container)).toHaveNoViolations()
    })

    it('renders the status after the offer title in the header', () => {
      renderBookableOfferSummary(props)

      const title = screen.getByRole('heading', { name: 'Test Offer' })
      const header = title.closest('.header-container')
      expect(header).toBeInstanceOf(HTMLElement)
      const status = within(header as HTMLElement).getByText('Publiée')
      expect(
        title.compareDocumentPosition(status) & Node.DOCUMENT_POSITION_FOLLOWING
      ).toBeTruthy()
    })

    it.each([
      { description: 'the offer name', expectedText: 'Test Offer' },
      {
        description: 'the venue public name',
        expectedText: 'Proposé par Test Venue',
      },
      {
        description: 'the number of participants',
        expectedText: '55 participants',
      },
      { description: 'the price', expectedText: '1000 euros' },
    ])('should render $description', ({ expectedText }) => {
      renderBookableOfferSummary(props)
      expect(screen.getByText(expectedText)).toBeInTheDocument()
    })

    it('should render the booking limit label and date', () => {
      renderBookableOfferSummary(props)

      expect(
        screen.getByText('Date limite de réservation :')
      ).toBeInTheDocument()
      expect(screen.getByText('31/12/2023')).toBeInTheDocument()
    })
  })

  it('should render the venue default name when venue has no public name', () => {
    const testProps = {
      offer: getCollectiveOfferFactory({
        venue: getCollectiveOfferVenueFactory({
          publicName: 'Venue 1',
          name: 'Venue 1',
          departementCode: '75',
        }),
      }),
    }

    renderBookableOfferSummary(testProps)
    expect(screen.getByText('Proposé par Venue 1')).toBeInTheDocument()
  })

  it("should render default recap value when value doesn't exist", () => {
    const testProps = {
      offer: getCollectiveOfferFactory({
        collectiveStock: null,
      }),
    }

    renderBookableOfferSummary(testProps)
    expect(screen.getAllByText('-')).toHaveLength(5)
  })

  it('should render "0 euro" price when offer is free', () => {
    const testProps = {
      offer: getCollectiveOfferFactory({
        collectiveStock: {
          id: 1,
          numberOfTickets: 50,
          numberOfTeachers: 5,
          price: 0,
          servicePrice: 0,
          collectiveAdditionalFees: [],
          bookingLimitDatetime: '2023-12-21T10:00:00Z',
          startDatetime: '2023-12-21T10:00:00Z',
          endDatetime: '2023-12-21T10:00:00Z',
          priceDetail: 'detail',
        },
      }),
    }

    renderBookableOfferSummary(testProps)
    expect(screen.getByText('0 euro')).toBeInTheDocument()
  })

  it('should render the location when location type is school', () => {
    const testProps = {
      offer: getCollectiveOfferFactory({
        location: {
          locationType: CollectiveLocationType.SCHOOL,
          location: null,
          locationComment: null,
        },
      }),
    }
    renderBookableOfferSummary(testProps)
    expect(
      screen.getByText('Dans l’établissement scolaire')
    ).toBeInTheDocument()
  })

  it('should render the location when location type is to be defined', () => {
    const testProps = {
      offer: getCollectiveOfferFactory({
        location: {
          locationType: CollectiveLocationType.TO_BE_DEFINED,
          location: null,
          locationComment: null,
        },
      }),
    }
    renderBookableOfferSummary(testProps)
    expect(
      screen.getByText('À déterminer avec l’enseignant')
    ).toBeInTheDocument()
  })

  it('should render the date of the offer when start and end date are not the same', () => {
    const testProps = {
      offer: getCollectiveOfferFactory({
        venue: getCollectiveOfferVenueFactory({
          publicName: 'Test Venue',
          departementCode: '75',
        }),
        collectiveStock: {
          id: 1,
          numberOfTickets: 50,
          numberOfTeachers: 5,
          price: 1000,
          servicePrice: 1000,
          collectiveAdditionalFees: [],
          startDatetime: '2023-12-21T10:00:00Z', // 11:00 in Paris (UTC+1)
          endDatetime: '2023-12-22T10:00:00Z', // 11:00 in Paris (UTC+1)
          bookingLimitDatetime: '2023-12-21T10:00:00Z', // 11:00 in Paris (UTC+1)
          priceDetail: 'detail',
        },
      }),
    }

    renderBookableOfferSummary(testProps)
    expect(
      screen.getByText('Du 21/12/2023 au 22/12/2023 - 11h00')
    ).toBeInTheDocument()
  })

  it('should render the "Modifier" action if editing is allowed', () => {
    renderBookableOfferSummary(props)
    const editButton = screen.getByLabelText('Modifier l’offre')
    expect(editButton).toBeInTheDocument()
  })

  it('should render the "Aperçu" action', () => {
    renderBookableOfferSummary(props)
    const previewButton = screen.getByText('Aperçu')
    expect(previewButton).toBeInTheDocument()
  })

  it('should not render the "Aperçu" action for an archived offer', () => {
    const testProps = {
      offer: getCollectiveOfferFactory({
        displayedStatus: CollectiveOfferDisplayedStatus.ARCHIVED,
      }),
    }

    renderBookableOfferSummary(testProps)
    const previewButton = screen.queryByText('Aperçu')
    expect(previewButton).not.toBeInTheDocument()
  })

  it('should not render the "Aperçu" action for a draft offer', () => {
    const testProps = {
      offer: getCollectiveOfferFactory({
        displayedStatus: CollectiveOfferDisplayedStatus.DRAFT,
      }),
    }

    renderBookableOfferSummary(testProps)
    const previewButton = screen.queryByText('Aperçu')
    expect(previewButton).not.toBeInTheDocument()
  })

  it('should render the "Dupliquer" action if duplication is allowed', () => {
    renderBookableOfferSummary(props)
    const duplicateButton = screen.getByText('Dupliquer')
    expect(duplicateButton).toBeInTheDocument()
  })

  it('should call the API to archive the offer when confirming in the modal', async () => {
    const mockPatchCollectiveOffersArchive = vi
      .spyOn(api, 'patchCollectiveOffersArchive')
      .mockResolvedValueOnce()

    renderBookableOfferSummary(props)

    const archiveButton = screen.getByText('Archiver')
    expect(archiveButton).toBeInTheDocument()

    await userEvent.click(archiveButton)

    const confirmButton = screen.getByText('Archiver l’offre')
    expect(
      screen.getByText('Êtes-vous sûr de vouloir archiver cette offre ?')
    ).toBeInTheDocument()

    await userEvent.click(confirmButton)

    await waitFor(() => {
      expect(mockPatchCollectiveOffersArchive).toHaveBeenCalledWith({
        body: { ids: [props.offer.id] },
      })
    })

    expect(
      screen.getByText('Êtes-vous sûr de vouloir archiver cette offre ?')
    ).not.toBeVisible()
  })

  it('should open the confirmation modal and call the API when confirming cancellation', async () => {
    const mockCancelCollectiveOfferBooking = vi
      .spyOn(api, 'cancelCollectiveOfferBooking')
      .mockResolvedValueOnce()

    renderBookableOfferSummary(props)
    const backButton = screen.getByRole('link', {
      name: 'Retour à la liste des offres',
    })

    const cancelButton = screen.getByRole('button', {
      name: 'Annuler la réservation',
    })
    await userEvent.click(cancelButton)

    expect(
      screen.getByText(/Êtes-vous sûr de vouloir annuler la réservation/i)
    ).toBeInTheDocument()

    const confirmButton = screen.getAllByRole('button', {
      name: /Annuler la réservation/i,
    })[1]
    await userEvent.click(confirmButton)

    expect(snackBarSuccess).toHaveBeenCalledWith(
      'Vous avez annulé la réservation de cette offre. Elle n’est donc plus visible sur ADAGE.',
      backButton.id
    )

    await waitFor(() => {
      expect(mockCancelCollectiveOfferBooking).toHaveBeenCalledWith({
        path: { offer_id: props.offer.id },
      })
    })

    expect(
      screen.getByText(/Êtes-vous sûr de vouloir annuler la réservation/i)
    ).not.toBeVisible()
  })

  it('should display an error notification if the cancellation API fails', async () => {
    vi.spyOn(api, 'cancelCollectiveOfferBooking').mockRejectedValueOnce(
      new Error('Erreur API')
    )

    renderBookableOfferSummary(props)

    const cancelButton = screen.getAllByText('Annuler la réservation')[0]
    await userEvent.click(cancelButton)

    const confirmButton = screen.getAllByRole('button', {
      name: /Annuler la réservation/i,
    })[1]
    await userEvent.click(confirmButton)

    expect(snackBarError).toHaveBeenCalledWith(
      'Une erreur est survenue lors de l’annulation de la réservation.'
    )
  })

  it('should display an error notification if offer.id is missing when cancelling', async () => {
    const invalidProps = {
      ...props,
      offer: { ...props.offer, id: 0 },
    }

    renderBookableOfferSummary(invalidProps)

    const cancelButton = screen.getAllByText('Annuler la réservation')[0]
    await userEvent.click(cancelButton)

    const confirmButton = screen.getAllByRole('button', {
      name: /Annuler la réservation/i,
    })[1]
    await userEvent.click(confirmButton)

    expect(snackBarError).toHaveBeenCalledWith(
      'L’identifiant de l’offre n’est pas valide.'
    )
  })

  it('should log event when clicking "Dupliquer" button', async () => {
    vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
      logEvent: mockLogEvent,
    }))

    renderBookableOfferSummary(props)

    const duplicateOffer = screen.getByRole('button', {
      name: 'Dupliquer',
    })
    await userEvent.click(duplicateOffer)

    expect(mockLogEvent).toHaveBeenNthCalledWith(
      1,
      Events.CLICKED_DUPLICATE_BOOKABLE_OFFER,
      {
        offerId: props.offer.id,
        offerType: 'collective',
        offerStatus: CollectiveOfferDisplayedStatus.PUBLISHED,
      }
    )
  })

  describe('when the selected partner venue is closed', () => {
    const closedVenueOptions: RenderWithProvidersOptions = {
      storeOverrides: {
        user: {
          currentUser: sharedCurrentUserFactory(),
          selectedPartnerVenue: makeGetVenueResponseModel({
            id: 1,
            state: VenueState.CLOSED,
          }),
        },
      },
    }

    it('should not render the "Modifier", "Dupliquer", "Archiver" and "Annuler la réservation" actions', () => {
      renderBookableOfferSummary(props, closedVenueOptions)

      expect(
        screen.queryByLabelText('Modifier l’offre')
      ).not.toBeInTheDocument()
      expect(screen.queryByText('Dupliquer')).not.toBeInTheDocument()
      expect(screen.queryByText('Archiver')).not.toBeInTheDocument()
      expect(screen.getByText('Annuler la réservation')).not.toBeVisible()
    })

    it('should still render the "Aperçu" action', () => {
      renderBookableOfferSummary(props, closedVenueOptions)

      expect(screen.getByText('Aperçu')).toBeVisible()
    })
  })

  it('should have the correct url for the "Retour à la liste des offres" button', () => {
    renderBookableOfferSummary(props)

    const listButton = screen.getByRole('link', {
      name: 'Retour à la liste des offres',
    })
    expect(listButton).toHaveAttribute('href', '/offres/collectives')
  })
})
