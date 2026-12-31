import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { addDays } from 'date-fns'

import { api } from '@/apiClient/api'
import { OfferStatus } from '@/apiClient/v1'
import * as useAnalytics from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import * as useSnackBar from '@/commons/hooks/useSnackBar'
import { getIndividualOfferFactory } from '@/commons/utils/factories/individualApiFactories'
import {
  type RenderWithProvidersOptions,
  renderWithProviders,
} from '@/commons/utils/renderWithProviders'

import {
  StatusToggleButton,
  type StatusToggleButtonProps,
} from './StatusToggleButton'

const mockLogEvent = vi.fn()

const renderStatusToggleButton = (
  props: StatusToggleButtonProps,
  options?: RenderWithProvidersOptions
) => renderWithProviders(<StatusToggleButton {...props} />, options)

describe('StatusToggleButton', () => {
  let props: StatusToggleButtonProps
  const offerId = 12
  beforeEach(() => {
    props = {
      offer: getIndividualOfferFactory({
        id: offerId,
        isActive: true,
        status: OfferStatus.ACTIVE,
      }),
    }
  })

  it('should deactivate an offer and confirm', async () => {
    const user = userEvent.setup()
    // given
    const toggle = vi.spyOn(api, 'patchOffersActiveStatus').mockResolvedValue()
    const snackBarSuccess = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockImplementation(() => ({
      success: snackBarSuccess,
      error: vi.fn(),
    }))

    // when
    renderStatusToggleButton(props)

    // then
    await user.click(screen.getByRole('button', { name: /Mettre en pause/ }))

    expect(toggle).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Désactiver l’offre' }))
    expect(toggle).toHaveBeenCalledTimes(1)
    expect(toggle).toHaveBeenNthCalledWith(1, {
      body: { ids: [offerId], isActive: false },
    })
    expect(snackBarSuccess).toHaveBeenNthCalledWith(
      1,
      'L’offre a bien été mise en pause.'
    )
  })

  it('should activate an offer and confirm', async () => {
    const user = userEvent.setup()
    // given
    vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
      logEvent: mockLogEvent,
    }))
    const toggleFunction = vi
      .spyOn(api, 'patchOffersActiveStatus')
      .mockResolvedValue()
    const snackBarSuccess = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockImplementation(() => ({
      success: snackBarSuccess,
      error: vi.fn(),
    }))

    props.offer = getIndividualOfferFactory({
      id: offerId,
      isActive: false,
      status: OfferStatus.INACTIVE,
    })

    // when
    renderStatusToggleButton(props)

    // then
    await user.click(screen.getByText(/Publier/))
    expect(toggleFunction).toHaveBeenCalledTimes(1)
    expect(toggleFunction).toHaveBeenNthCalledWith(1, {
      body: { ids: [offerId], isActive: true },
    })
    expect(snackBarSuccess).toHaveBeenNthCalledWith(
      1,
      'L’offre a bien été publiée.'
    )
    expect(mockLogEvent).not.toHaveBeenCalled()
  })

  it('should display error', async () => {
    const user = userEvent.setup()
    // given
    const toggleFunction = vi
      .spyOn(api, 'patchOffersActiveStatus')
      .mockRejectedValue({})
    const snackBarError = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockImplementation(() => ({
      error: snackBarError,
      success: vi.fn(),
    }))

    // when
    renderStatusToggleButton(props)

    // then
    await user.click(screen.getByText(/Mettre en pause/))
    await user.click(screen.getByRole('button', { name: 'Désactiver l’offre' }))
    expect(toggleFunction).toHaveBeenCalledTimes(1)
    expect(snackBarError).toHaveBeenNthCalledWith(
      1,
      'Une erreur est survenue, veuillez réessayer ultérieurement.'
    )
  })

  it('should display publication confirmation modal when publication date is in the future', async () => {
    const user = userEvent.setup()
    vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
      logEvent: mockLogEvent,
    }))
    const futureDate = addDays(new Date(), 1)
    props.offer = getIndividualOfferFactory({
      id: offerId,
      isActive: false,
      publicationDate: futureDate.toISOString(),
      status: OfferStatus.INACTIVE,
    })

    renderStatusToggleButton(props)
    await user.click(screen.getByText(/Publier/))

    expect(
      await screen.findByText(
        /Attention, vous allez publier une offre programmée/
      )
    ).toBeInTheDocument()
    await user.click(screen.getByText(/Confirmer/))
    expect(mockLogEvent).toHaveBeenCalledWith(
      Events.CLICKED_PUBLISH_FUTURE_OFFER_EARLIER,
      {
        offerId: 12,
        offerType: 'individual',
      }
    )
  })

  it('should not display publication confirmation modal when offer is already published', async () => {
    const user = userEvent.setup()
    const toggle = vi.spyOn(api, 'patchOffersActiveStatus').mockResolvedValue()

    const futureDate = addDays(new Date(), 1)
    props.offer = getIndividualOfferFactory({
      id: offerId,
      isActive: true,
      publicationDate: futureDate.toISOString(),
      status: OfferStatus.ACTIVE,
    })

    renderStatusToggleButton(props)

    await user.click(screen.getByText(/Mettre en pause/))

    expect(toggle).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Désactiver l’offre' }))
    expect(toggle).toHaveBeenCalledTimes(1)
  })

  it('should cancel deactivation without changing the offer', async () => {
    const user = userEvent.setup()
    const toggle = vi.spyOn(api, 'patchOffersActiveStatus').mockResolvedValue()
    renderStatusToggleButton(props)
    const button = screen.getByRole('button', { name: 'Mettre en pause' })

    await user.click(button)
    expect(
      screen.getByRole('dialog', {
        name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
      })
    ).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    expect(toggle).not.toHaveBeenCalled()
    expect(button).toHaveFocus()
  })
})
