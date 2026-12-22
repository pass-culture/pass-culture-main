import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { addDays, subDays } from 'date-fns'

import { api } from '@/apiClient/api'
import {
  type GetIndividualOfferResponseModelV2,
  OfferStatus,
} from '@/apiClient/v1'
import {
  getIndividualOfferFactory,
  getOfferStockFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { SnackBarContainer } from '@/components/SnackBarContainer/SnackBarContainer'

import {
  getPatchOfferPayloadFromFormValues,
  OfferPublicationEdition,
  type OfferPublicationEditionProps,
} from './OfferPublicationEdition'
import type { EventPublicationEditionFormValues } from './OfferPublicationEditionForm/types'

vi.mock('@/apiClient/api', () => ({
  api: {
    patchOffer: vi.fn(),
    getStocks: vi.fn(),
  },
}))

const venue = makeGetVenueResponseModel({ id: 1 })

function renderOfferPublicationEdition(props: OfferPublicationEditionProps) {
  return renderWithProviders(
    <>
      <OfferPublicationEdition {...props} />
      <SnackBarContainer />
    </>,
    {
      storeOverrides: {
        user: { selectedPartnerVenue: venue },
      },
    }
  )
}

describe('OfferPublicationEdition', () => {
  beforeEach(() => {
    vi.spyOn(api, 'getStocks').mockResolvedValue({
      stocks: [getOfferStockFactory()],
      totalStockCount: 1,
      editedStockCount: 1,
    })
  })

  it('should open and close the drawer', async () => {
    renderOfferPublicationEdition({ offer: getIndividualOfferFactory() })

    await userEvent.click(
      screen.getByRole('button', { name: 'Gérer la publication' })
    )

    expect(screen.getByText('Publication et réservation')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Annuler' }))

    expect(screen.queryByText('Publication et réservation')).not.toBeVisible()
  })

  it('should patch the offer when submitting the form', async () => {
    const patchSpy = vi.spyOn(api, 'patchOffer')

    renderOfferPublicationEdition({ offer: getIndividualOfferFactory() })

    await userEvent.click(
      screen.getByRole('button', { name: 'Gérer la publication' })
    )

    await userEvent.click(screen.getByRole('button', { name: 'Enregistrer' }))

    expect(patchSpy).toHaveBeenCalledOnce()
  })

  it('should confirm before saving a deactivated offer', async () => {
    const user = userEvent.setup()
    const patchSpy = vi
      .spyOn(api, 'patchOffer')
      .mockResolvedValue(
        getIndividualOfferFactory({ publicationDatetime: null })
      )
    renderOfferPublicationEdition({
      offer: getIndividualOfferFactory({
        isActive: true,
        publicationDatetime: subDays(new Date(), 1).toISOString(),
      }),
    })

    await user.click(
      screen.getByRole('button', { name: 'Gérer la publication' })
    )
    await user.click(
      await screen.findByRole('button', { name: 'Mettre en pause l’offre' })
    )
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    expect(
      screen.getByRole('dialog', {
        name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
      })
    ).toBeInTheDocument()
    expect(patchSpy).not.toHaveBeenCalled()
    await user.click(
      within(
        screen.getByRole('dialog', {
          name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
        })
      ).getByRole('button', { name: 'Désactiver l’offre' })
    )
    expect(patchSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        body: { publicationDatetime: null, bookingAllowedDatetime: null },
      })
    )
    await waitFor(() =>
      expect(
        screen.getByRole('button', { name: 'Gérer la publication' })
      ).toHaveFocus()
    )
    expect(
      screen.queryByRole('dialog', { name: 'Publication et réservation' })
    ).not.toBeInTheDocument()
  })

  it('should focus the manage button once a slow deactivation save completes', async () => {
    const user = userEvent.setup()
    let resolvePatch: (offer: GetIndividualOfferResponseModelV2) => void =
      () => {}
    vi.spyOn(api, 'patchOffer').mockImplementation(
      () =>
        new Promise<GetIndividualOfferResponseModelV2>((resolve) => {
          resolvePatch = resolve
        })
    )
    renderOfferPublicationEdition({
      offer: getIndividualOfferFactory({
        isActive: true,
        publicationDatetime: subDays(new Date(), 1).toISOString(),
      }),
    })

    await user.click(
      screen.getByRole('button', { name: 'Gérer la publication' })
    )
    await user.click(
      await screen.findByRole('button', { name: 'Mettre en pause l’offre' })
    )
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))
    await user.click(
      within(
        screen.getByRole('dialog', {
          name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
        })
      ).getByRole('button', { name: 'Désactiver l’offre' })
    )

    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Enregistrer' })).toHaveFocus()
    )

    resolvePatch(getIndividualOfferFactory({ publicationDatetime: null }))

    await waitFor(() =>
      expect(
        screen.getByRole('button', { name: 'Gérer la publication' })
      ).toHaveFocus()
    )
  })

  it.each(['Annuler', 'Fermer la boite de dialogue', 'Escape'])(
    'should leave publication changes unsaved when closing deactivation with %s',
    async (action) => {
      const user = userEvent.setup()
      const patchSpy = vi.spyOn(api, 'patchOffer')
      renderOfferPublicationEdition({
        offer: getIndividualOfferFactory({
          isActive: true,
          publicationDatetime: subDays(new Date(), 1).toISOString(),
        }),
      })

      await user.click(
        screen.getByRole('button', { name: 'Gérer la publication' })
      )
      await user.click(
        await screen.findByRole('button', { name: 'Désactiver l’offre' })
      )
      await user.click(screen.getByRole('button', { name: 'Enregistrer' }))
      const dialog = screen.getByRole('dialog', {
        name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
      })
      if (action === 'Escape') {
        await user.keyboard('{Escape}')
      } else {
        await user.click(within(dialog).getByRole('button', { name: action }))
      }

      expect(patchSpy).not.toHaveBeenCalled()
      await waitFor(() =>
        expect(
          screen.getByRole('button', { name: 'Enregistrer' })
        ).toHaveFocus()
      )
    }
  )

  it('should display an error message if the patch fails', async () => {
    vi.spyOn(api, 'patchOffer').mockRejectedValueOnce('error')

    renderOfferPublicationEdition({ offer: getIndividualOfferFactory() })

    await userEvent.click(
      screen.getByRole('button', { name: 'Gérer la publication' })
    )

    await userEvent.click(
      await screen.findByRole('button', { name: 'Enregistrer' })
    )

    expect(
      screen.getAllByText(
        'Une erreur est survenue lors de la modification de l’offre'
      ).length
    ).toBeGreaterThan(0)
  })

  it('should format the payload to patch the offer', () => {
    const offer = getIndividualOfferFactory({
      status: OfferStatus.ACTIVE,
      isEvent: true,
      publicationDatetime: subDays(new Date(), 1).toISOString(),
      bookingAllowedDatetime: undefined,
    })

    const values: EventPublicationEditionFormValues = {
      isPaused: false,
      publicationMode: 'now',
      bookingAllowedMode: 'now',
    }

    const tomorrow = addDays(new Date(), 1).toISOString()
    const [tomorrowDate, tomorrowTime] = tomorrow.split('.')[0].split('T')

    expect(getPatchOfferPayloadFromFormValues(offer, venue, values)).toEqual(
      expect.objectContaining({
        publicationDatetime: 'now',
        bookingAllowedDatetime: null,
      })
    )

    expect(
      getPatchOfferPayloadFromFormValues(offer, venue, {
        ...values,
        publicationMode: 'later',
        publicationDate: tomorrowDate,
        publicationTime: tomorrowTime,
      })
    ).toEqual(
      expect.objectContaining({
        bookingAllowedDatetime: null,
        publicationDatetime: expect.stringContaining(tomorrowDate),
      })
    )

    expect(
      getPatchOfferPayloadFromFormValues(offer, venue, {
        ...values,
        bookingAllowedMode: 'later',
        bookingAllowedDate: tomorrowDate,
        bookingAllowedTime: tomorrowTime,
      })
    ).toEqual(
      expect.objectContaining({
        publicationDatetime: 'now',
        bookingAllowedDatetime: expect.stringContaining(tomorrowDate),
      })
    )
  })
})
