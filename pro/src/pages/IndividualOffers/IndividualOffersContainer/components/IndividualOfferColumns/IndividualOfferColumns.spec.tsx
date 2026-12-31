import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import * as useSnackBar from 'commons/hooks/useSnackBar'
import { FORMAT_DD_MM_YYYY } from 'commons/utils/date'
import {
  eventOfferResponseModel,
  getIndividualOfferFactory,
  thingOfferResponseModel,
} from 'commons/utils/factories/individualApiFactories'
import { format } from 'date-fns'

import { api } from '@/apiClient/api'
import type {
  EventOfferResponseModel,
  ThingOfferResponseModel,
} from '@/apiClient/v1'
import { FormatEnum, NatureEnum, OfferStatus } from '@/apiClient/v1'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import alertErrorSign from '@/pages/IndividualOffers/common/assets/alert-error-sign.webp'
import { Table, TableVariant } from '@/ui-kit/Table/Table'

import { getIndividualOfferColumns } from './IndividualOfferColumns'

vi.mock('@/app/App/analytics/firebase', () => ({
  useAnalytics: () => ({ logEvent: vi.fn() }),
}))

const renderOffer = (
  offer: ThingOfferResponseModel | EventOfferResponseModel,
  isThing: boolean,
  offerStatus: OfferStatus = OfferStatus.ACTIVE,
  isReadOnly = true,
  onOfferRemoved?: (offerId: number) => void | Promise<void>,
  isNFDEnabled?: boolean
) => {
  const columns = getIndividualOfferColumns({
    isThing,
    offerStatus,
    isReadOnly,
    onOfferRemoved,
    isNFDEnabled,
  })

  return renderWithProviders(
    <Table
      columns={columns}
      data={[offer]}
      isLoading={false}
      variant={TableVariant.COLLAPSE}
      noResult={{ message: '', onFilterReset: vi.fn() }}
      noData={{ hasNoData: false, message: { icon: '', title: '' } }}
    />,
    {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }),
        },
      },
    }
  )
}

describe('getIndividualOfferColumns', () => {
  afterEach(() => vi.restoreAllMocks())

  it('should show thing columns, formatted values, and an edition link', () => {
    const offer = thingOfferResponseModel({ remainingQuantity: 12345 })

    renderOffer(offer, true)

    expect(screen.getByRole('link', { name: 'Thing offer' })).toHaveAttribute(
      'href',
      '/offre/individuelle/123/visibilite'
    )
    expect(screen.getByRole('cell', { name: /12/ }).textContent).toBe('12 345')
    expect(screen.getByText('4')).toBeInTheDocument()
    expect(
      getIndividualOfferColumns({
        isThing: true,
        offerStatus: OfferStatus.ACTIVE,
        isReadOnly: true,
      }).map(({ id }) => id)
    ).toEqual(['name', 'stocks', 'bookingsCount'])
  })

  it('should show event location, date and unlimited stock', () => {
    renderOffer(eventOfferResponseModel(), false)

    expect(screen.getByText('-')).toBeInTheDocument()
    expect(screen.getByText('Illimité')).toBeInTheDocument()
    expect(
      getIndividualOfferColumns({
        isThing: false,
        offerStatus: OfferStatus.ACTIVE,
        isReadOnly: true,
      }).map(({ id }) => id)
    ).toContain('address')
    expect(
      screen.getByText(format(new Date('2026-11-27'), FORMAT_DD_MM_YYYY))
    ).toBeInTheDocument()
  })

  it('should show event dates', () => {
    renderOffer(
      { ...eventOfferResponseModel(), lastBeginningDate: '2027-11-27' },
      false
    )

    const expectedDateStr = 'Du 27/11/2026 au 27/11/2027'
    expect(screen.getByText(expectedDateStr)).toBeInTheDocument()
  })

  it('should link draft offers to creation and omit actions in read-only mode', () => {
    renderOffer(thingOfferResponseModel(), true, OfferStatus.DRAFT)

    expect(screen.getByRole('link', { name: 'Thing offer' })).toHaveAttribute(
      'href',
      '/offre/individuelle/123/creation/description'
    )
    expect(
      getIndividualOfferColumns({
        isThing: true,
        offerStatus: OfferStatus.DRAFT,
      }).map(({ id }) => id)
    ).toContain('actions')
    expect(
      getIndividualOfferColumns({
        isThing: true,
        offerStatus: OfferStatus.DRAFT,
        isReadOnly: true,
      }).map(({ id }) => id)
    ).not.toContain('actions')
  })

  it.each([
    [true, '/offre/individuelle/v2/123/creation/description'],
    [false, '/offre/individuelle/123/creation/description'],
  ])(
    'should use the same draft link for the name and action when NFD is %s',
    async (isNFDEnabled, expectedLink) => {
      const user = userEvent.setup()
      renderOffer(
        thingOfferResponseModel({
          nature: NatureEnum.BIEN,
          format: FormatEnum.LIVRE_PAPIER,
        }),
        true,
        OfferStatus.DRAFT,
        false,
        undefined,
        isNFDEnabled
      )

      expect(screen.getByRole('link', { name: 'Thing offer' })).toHaveAttribute(
        'href',
        expectedLink
      )
      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )
      expect(
        screen.getByRole('menuitem', { name: 'Modifier l’offre' })
      ).toHaveAttribute('href', expectedLink)
    }
  )

  it('should name the action buttons after the offer', () => {
    renderOffer(
      thingOfferResponseModel({ name: 'Mon offre' }),
      true,
      OfferStatus.ACTIVE,
      false
    )

    expect(
      screen.getByRole('button', {
        name: 'Voir les actions de l’offre Mon offre',
      })
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Mettre à la une l’offre Mon offre' })
    ).toBeInTheDocument()
  })

  it.each([
    [OfferStatus.ACTIVE, 'Accéder aux stocks'],
    [OfferStatus.SOLD_OUT, 'Ajouter du stock'],
  ])(
    'should show the designed actions for a %s thing offer',
    async (status, stockLabel) => {
      const user = userEvent.setup()
      renderOffer(thingOfferResponseModel(), true, status, false)

      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )

      expect(
        screen.getAllByRole('menuitem').map((item) => item.textContent)
      ).toEqual(['Modifier l’offre', stockLabel, 'Désactiver l’offre'])
      expect(
        screen.getByRole('menuitem', { name: 'Modifier l’offre' })
      ).toHaveAttribute('href', '/offre/individuelle/123/edition/description')
      expect(
        screen.getByRole('menuitem', { name: stockLabel })
      ).toHaveAttribute('href', expect.stringContaining('/edition/tarifs'))
    }
  )

  it.each([
    [true, '/offre/individuelle/123/edition/tarifs'],
    [false, '/offre/individuelle/456/edition/horaires'],
  ])(
    'should open the stock dialog and navigate to %s offer stocks',
    async (isThing, stockLink) => {
      const upsertHeadlineOffer = vi.spyOn(api, 'upsertHeadlineOffer')
      const user = userEvent.setup()
      const { router } = renderOffer(
        isThing ? thingOfferResponseModel() : eventOfferResponseModel(),
        isThing,
        OfferStatus.SOLD_OUT,
        false
      )

      await user.click(screen.getByRole('button', { name: /^Mettre à la une/ }))

      const dialog = screen.getByRole('dialog', {
        name: 'Ajoutez du stock pour mettre votre offre à la une',
      })
      expect(
        within(dialog).getByText(
          'Pour être à la une, votre offre doit pouvoir être réservable sur l’application.'
        )
      ).toBeVisible()
      expect(dialog.querySelector('img')).toHaveAttribute('src', alertErrorSign)
      const link = within(dialog).getByRole('link', {
        name: 'Ajouter du stock',
      })
      expect(link).toHaveAttribute('href', stockLink)
      expect(upsertHeadlineOffer).not.toHaveBeenCalled()
      expect(
        screen.queryByRole('dialog', {
          name: 'Ajoutez une image pour mettre votre offre à la une',
        })
      ).not.toBeInTheDocument()

      await user.click(link)
      expect(router.state.location.pathname).toBe(stockLink)
      expect(upsertHeadlineOffer).not.toHaveBeenCalled()
    }
  )

  it.each(['Annuler', 'Fermer la boite de dialogue', 'Escape'])(
    'should close the sold-out headline dialog with %s',
    async (action) => {
      const user = userEvent.setup()
      renderOffer(thingOfferResponseModel(), true, OfferStatus.SOLD_OUT, false)
      const headlineButton = screen.getByRole('button', {
        name: /^Mettre à la une/,
      })
      await user.click(headlineButton)

      if (action === 'Escape') {
        fireEvent(
          screen.getByRole('dialog'),
          new Event('cancel', { bubbles: false, cancelable: true })
        )
      } else {
        await user.click(screen.getByRole('button', { name: action }))
      }

      await waitFor(() =>
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
      )
      expect(headlineButton).toHaveFocus()
    }
  )

  it.each([
    [OfferStatus.ACTIVE, 'Accéder aux stocks'],
    [OfferStatus.PUBLISHED, 'Accéder aux stocks'],
  ])(
    'should show the designed actions for a %s event offer',
    async (status, stockLabel) => {
      const user = userEvent.setup()
      renderOffer(eventOfferResponseModel(), false, status, false)

      expect(
        screen.getByRole('button', { name: /^Mettre à la une/ })
      ).toBeInTheDocument()
      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )

      expect(
        screen.getAllByRole('menuitem').map((item) => item.textContent)
      ).toEqual([
        'Modifier l’offre',
        stockLabel,
        'Lier à un temps fort',
        'Désactiver l’offre',
      ])
      expect(
        screen.getByRole('menuitem', { name: 'Modifier l’offre' })
      ).toHaveAttribute('href', expect.stringContaining('/edition/description'))
      expect(
        screen.getByRole('menuitem', { name: stockLabel })
      ).toHaveAttribute('href', expect.stringContaining('/edition/horaires'))
    }
  )

  it('should show the designed actions for a sold-out event offer', async () => {
    const user = userEvent.setup()
    renderOffer(eventOfferResponseModel(), false, OfferStatus.SOLD_OUT, false)

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )

    expect(
      screen.getAllByRole('menuitem').map((item) => item.textContent)
    ).toEqual(['Modifier l’offre', 'Ajouter du stock', 'Désactiver l’offre'])
    expect(
      screen.getByRole('menuitem', { name: 'Modifier l’offre' })
    ).toHaveAttribute('href', expect.stringContaining('/edition/description'))
    expect(
      screen.getByRole('menuitem', { name: 'Ajouter du stock' })
    ).toHaveAttribute('href', expect.stringContaining('/edition/horaires'))

    await user.click(
      screen.getByRole('menuitem', { name: 'Désactiver l’offre' })
    )
    expect(
      screen.getByRole('dialog', {
        name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
      })
    ).toBeInTheDocument()
  })

  it.each(['Annuler', 'Valider la sélection'])(
    'should open the highlight modal with the event’s existing selection and handle %s',
    async (action) => {
      const offer = eventOfferResponseModel()
      const updatedOffer = getIndividualOfferFactory({
        id: offer.id,
        highlightRequests: [{ id: 1, name: 'Temps fort existant' }],
      })
      const getOffer = vi.spyOn(api, 'getOffer').mockResolvedValue(updatedOffer)
      const postHighlight = vi
        .spyOn(api, 'postHighlightRequestOffer')
        .mockResolvedValue(updatedOffer)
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
      renderOffer(offer, false, OfferStatus.ACTIVE, false)

      const actionsButton = screen.getByRole('button', {
        name: /^Voir les actions de l’offre/,
      })
      await user.click(actionsButton)
      await user.click(
        screen.getByRole('menuitem', { name: 'Lier à un temps fort' })
      )

      expect(getOffer).toHaveBeenCalledWith({ path: { offer_id: offer.id } })
      expect(
        await screen.findByRole('heading', { name: 'Choisir un temps fort' })
      ).toBeInTheDocument()
      expect(
        await screen.findByRole('checkbox', { name: /Temps fort existant/ })
      ).toBeChecked()
      await user.click(screen.getByRole('button', { name: action }))
      await waitFor(() =>
        expect(
          screen.queryByRole('heading', { name: 'Choisir un temps fort' })
        ).not.toBeInTheDocument()
      )
      expect(actionsButton).toHaveFocus()
      if (action === 'Valider la sélection') {
        expect(postHighlight).toHaveBeenCalledWith({
          path: { offer_id: offer.id },
          body: { highlightIds: [1] },
        })
      } else {
        expect(postHighlight).not.toHaveBeenCalled()
      }
    }
  )

  it('should report a highlight loading failure without opening an empty selection', async () => {
    vi.spyOn(api, 'getOffer').mockRejectedValue(new Error('Failed'))
    const error = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockReturnValue({
      success: vi.fn(),
      error,
    })
    const user = userEvent.setup()
    renderOffer(eventOfferResponseModel(), false, OfferStatus.ACTIVE, false)

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Lier à un temps fort' })
    )

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith(
        'Une erreur est survenue lors du chargement des temps forts de l’offre'
      )
    )
    expect(
      screen.queryByRole('heading', { name: 'Choisir un temps fort' })
    ).not.toBeInTheDocument()
  })

  it.each([OfferStatus.ACTIVE, OfferStatus.PUBLISHED, OfferStatus.SCHEDULED])(
    'should deactivate a %s event offer after confirmation',
    async (status) => {
      const patch = vi.spyOn(api, 'patchOffersActiveStatus').mockResolvedValue()
      const onOfferRemoved = vi.fn()
      const offer = eventOfferResponseModel()
      const user = userEvent.setup()
      renderOffer(offer, false, status, false, onOfferRemoved)

      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )
      await user.click(
        screen.getByRole('menuitem', { name: 'Désactiver l’offre' })
      )
      expect(patch).not.toHaveBeenCalled()
      expect(
        screen.getByRole('dialog', {
          name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
        })
      ).toBeInTheDocument()
      await user.click(
        screen.getByRole('button', { name: 'Désactiver l’offre' })
      )

      await waitFor(() =>
        expect(patch).toHaveBeenCalledWith({
          body: { ids: [offer.id], isActive: false },
        })
      )
      expect(onOfferRemoved).toHaveBeenCalledOnce()
    }
  )

  it.each([true, false])(
    'should confirm deactivation of a single offer (isThing: %s)',
    async (isThing) => {
      const patch = vi.spyOn(api, 'patchOffersActiveStatus').mockResolvedValue()
      const user = userEvent.setup()
      renderOffer(
        isThing ? thingOfferResponseModel() : eventOfferResponseModel(),
        isThing,
        OfferStatus.ACTIVE,
        false
      )

      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )
      await user.click(
        screen.getByRole('menuitem', { name: 'Désactiver l’offre' })
      )
      const dialog = screen.getByRole('dialog', {
        name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
      })
      expect(
        within(dialog).getByText(/Les réservations en cours restent valides/)
      ).toBeVisible()
      await user.click(within(dialog).getByRole('button', { name: 'Annuler' }))
      expect(patch).not.toHaveBeenCalled()
    }
  )

  it.each([
    [OfferStatus.SCHEDULED, 'Désactiver l’offre', '/edition/description', true],
    [OfferStatus.DRAFT, 'Supprimer l’offre', '/creation/description', true],
    [
      OfferStatus.SCHEDULED,
      'Désactiver l’offre',
      '/edition/description',
      false,
    ],
    [OfferStatus.DRAFT, 'Supprimer l’offre', '/creation/description', false],
  ])(
    'should show the designed actions for a %s offer with %s linking to %s (isThing: %s)',
    async (status, action, link, isThing) => {
      const user = userEvent.setup()
      renderOffer(
        isThing ? thingOfferResponseModel() : eventOfferResponseModel(),
        isThing,
        status,
        false
      )

      expect(
        screen.queryByRole('button', { name: /^Mettre à la une/ })
      ).not.toBeInTheDocument()
      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )

      expect(
        screen.getAllByRole('menuitem').map((item) => item.textContent)
      ).toEqual(['Modifier l’offre', action])
      expect(
        screen.getByRole('menuitem', { name: 'Modifier l’offre' })
      ).toHaveAttribute('href', expect.stringContaining(link))
    }
  )

  it.each([
    [OfferStatus.PENDING, true],
    [OfferStatus.REJECTED, true],
    [OfferStatus.PENDING, false],
    [OfferStatus.REJECTED, false],
  ])(
    'should show only an eye link for a %s offer (isThing: %s)',
    (status, isThing) => {
      const offer = isThing
        ? thingOfferResponseModel()
        : eventOfferResponseModel()
      renderOffer(offer, isThing, status, false)

      expect(
        screen.getByRole('link', { name: /^Voir l’offre/ })
      ).toHaveAttribute('href', `/offre/individuelle/${offer.id}/visibilite`)
      expect(
        screen.queryByRole('button', { name: /^Mettre à la une/ })
      ).not.toBeInTheDocument()
      expect(
        screen.queryByRole('button', { name: /^Voir les actions de l’offre/ })
      ).not.toBeInTheDocument()
    }
  )

  it.each([true, false])(
    'should show the specific actions for an expired offer (isThing: %s)',
    async (isThing) => {
      const user = userEvent.setup()
      renderOffer(
        isThing ? thingOfferResponseModel() : eventOfferResponseModel(),
        isThing,
        OfferStatus.EXPIRED,
        false
      )

      expect(
        screen.queryByRole('button', { name: /^Mettre à la une/ })
      ).not.toBeInTheDocument()
      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )

      expect(
        screen.getAllByRole('menuitem').map((item) => item.textContent)
      ).toEqual(['Modifier l’offre', 'Modifier la date limite'])
      expect(
        screen.getByRole('menuitem', { name: 'Modifier l’offre' })
      ).toHaveAttribute('href', expect.stringContaining('/edition/description'))
      expect(
        screen.getByRole('menuitem', { name: 'Modifier la date limite' })
      ).toHaveAttribute(
        'href',
        expect.stringContaining(
          isThing ? '/edition/tarifs' : '/edition/horaires'
        )
      )
    }
  )

  it.each([true, false])(
    'should publish an inactive offer from its actions menu (isThing: %s)',
    async (isThing) => {
      const patch = vi.spyOn(api, 'patchOffersActiveStatus').mockResolvedValue()
      const onOfferRemoved = vi.fn()
      const user = userEvent.setup()
      const offer = isThing
        ? thingOfferResponseModel()
        : eventOfferResponseModel()
      renderOffer(offer, isThing, OfferStatus.INACTIVE, false, onOfferRemoved)

      expect(
        screen.queryByRole('button', { name: /^Mettre à la une/ })
      ).not.toBeInTheDocument()
      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )

      expect(
        screen.getAllByRole('menuitem').map((item) => item.textContent)
      ).toEqual(['Modifier l’offre', 'Publier l’offre'])
      await user.click(
        screen.getByRole('menuitem', { name: 'Publier l’offre' })
      )

      await waitFor(() =>
        expect(patch).toHaveBeenCalledWith({
          body: { ids: [offer.id], isActive: true },
        })
      )
      expect(onOfferRemoved).toHaveBeenCalledOnce()
    }
  )

  it('should show the stock action for a published thing offer', async () => {
    const user = userEvent.setup()
    renderOffer(thingOfferResponseModel(), true, OfferStatus.PUBLISHED, false)

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )

    expect(
      screen.getAllByRole('menuitem').map((item) => item.textContent)
    ).toEqual(['Voir l’offre', 'Stocks'])
    expect(
      screen.getByRole('menuitem', { name: 'Voir l’offre' })
    ).toHaveAttribute('href', '/offre/individuelle/123/visibilite')
    expect(screen.getByRole('menuitem', { name: 'Stocks' })).toHaveAttribute(
      'href',
      expect.stringContaining('/edition/tarifs')
    )
  })

  it.each([
    [OfferStatus.SCHEDULED, false],
    [OfferStatus.DRAFT, false],
    [OfferStatus.PENDING, false],
    [OfferStatus.INACTIVE, false],
    [OfferStatus.ACTIVE, true],
    [OfferStatus.SOLD_OUT, true],
    [OfferStatus.EXPIRED, true],
    [OfferStatus.REJECTED, true],
  ])(
    'should handle the bookings column for a %s offer (displayed: %s)',
    (status, isDisplayed) => {
      const columnIds = getIndividualOfferColumns({
        isThing: true,
        offerStatus: status,
        isReadOnly: true,
      }).map(({ id }) => id)

      expect(columnIds.includes('bookingsCount')).toBe(isDisplayed)
    }
  )

  it('should crop long names and addresses with their full value as title', () => {
    const name = 'Un nom d’offre vraiment très long '.repeat(5).trim()
    renderOffer(
      { ...eventOfferResponseModel(), name },
      false,
      OfferStatus.ACTIVE
    )

    expect(screen.getByText(name)).toHaveAttribute('title', name)
    expect(screen.getByText('-')).toHaveAttribute('title', '-')
  })

  it('should report publication failures without refreshing the offer', async () => {
    vi.spyOn(api, 'patchOffersActiveStatus').mockRejectedValue(
      new Error('Failed')
    )
    const error = vi.fn()
    const success = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockReturnValue({ success, error })
    const onOfferRemoved = vi.fn()
    const user = userEvent.setup()
    renderOffer(
      thingOfferResponseModel(),
      true,
      OfferStatus.INACTIVE,
      false,
      onOfferRemoved
    )

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )
    await user.click(screen.getByRole('menuitem', { name: 'Publier l’offre' }))

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith(
        'Une erreur est survenue lors de l’activation de l’offre'
      )
    )
    expect(success).not.toHaveBeenCalled()
    expect(onOfferRemoved).not.toHaveBeenCalled()
  })

  it('should deactivate a scheduled thing offer after confirmation', async () => {
    const patch = vi.spyOn(api, 'patchOffersActiveStatus').mockResolvedValue()
    const onOfferRemoved = vi.fn()
    const user = userEvent.setup()
    renderOffer(
      thingOfferResponseModel(),
      true,
      OfferStatus.SCHEDULED,
      false,
      onOfferRemoved
    )

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Désactiver l’offre' })
    )
    await user.click(screen.getByRole('button', { name: 'Désactiver l’offre' }))

    await waitFor(() =>
      expect(patch).toHaveBeenCalledWith({
        body: { ids: [123], isActive: false },
      })
    )
    expect(onOfferRemoved).toHaveBeenCalledOnce()
  })

  it.each([true, false])(
    'should delete a draft only after confirmation (isThing: %s)',
    async (isThing) => {
      const deleteOffer = vi.spyOn(api, 'deleteDraftOffers').mockResolvedValue()
      const onOfferRemoved = vi.fn()
      const offer = isThing
        ? thingOfferResponseModel()
        : eventOfferResponseModel()
      const user = userEvent.setup()
      renderOffer(offer, isThing, OfferStatus.DRAFT, false, onOfferRemoved)

      await user.click(
        screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
      )
      await user.click(
        screen.getByRole('menuitem', { name: 'Supprimer l’offre' })
      )
      expect(deleteOffer).not.toHaveBeenCalled()
      expect(
        screen.getByRole('dialog', {
          name: 'Êtes-vous sûr de vouloir supprimer votre offre brouillon ?',
        })
      ).toBeInTheDocument()
      await user.click(
        screen.getByRole('button', { name: 'Supprimer cette offre' })
      )

      await waitFor(() =>
        expect(deleteOffer).toHaveBeenCalledWith({
          body: { ids: [offer.id] },
        })
      )
      expect(onOfferRemoved).toHaveBeenCalledOnce()
    }
  )

  it('should report a draft deletion failure without removing the offer', async () => {
    vi.spyOn(api, 'deleteDraftOffers').mockRejectedValue(new Error('Failed'))
    const error = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockReturnValue({
      success: vi.fn(),
      error,
    })
    const onOfferRemoved = vi.fn()
    const user = userEvent.setup()
    renderOffer(
      thingOfferResponseModel(),
      true,
      OfferStatus.DRAFT,
      false,
      onOfferRemoved
    )

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Supprimer l’offre' })
    )
    await user.click(
      screen.getByRole('button', { name: 'Supprimer cette offre' })
    )

    await waitFor(() => expect(error).toHaveBeenCalled())
    expect(onOfferRemoved).not.toHaveBeenCalled()
  })

  it('should confirm deactivation before updating the offer', async () => {
    const patch = vi.spyOn(api, 'patchOffersActiveStatus').mockResolvedValue()
    const onOfferDeactivated = vi.fn()
    const user = userEvent.setup()
    renderOffer(
      thingOfferResponseModel(),
      true,
      OfferStatus.ACTIVE,
      false,
      onOfferDeactivated
    )

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Désactiver l’offre' })
    )
    expect(patch).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Annuler' }))
    expect(patch).not.toHaveBeenCalled()

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Désactiver l’offre' })
    )
    await user.click(screen.getByRole('button', { name: 'Désactiver l’offre' }))

    await waitFor(() =>
      expect(patch).toHaveBeenCalledWith({
        body: { ids: [123], isActive: false },
      })
    )
    await waitFor(() => expect(onOfferDeactivated).toHaveBeenCalledOnce())
  })

  it('should report deactivation failures without refreshing the offer', async () => {
    vi.spyOn(api, 'patchOffersActiveStatus').mockRejectedValue(
      new Error('Failed')
    )
    const error = vi.fn()
    vi.spyOn(useSnackBar, 'useSnackBar').mockReturnValue({
      success: vi.fn(),
      error,
    })
    const onOfferDeactivated = vi.fn()
    const user = userEvent.setup()
    renderOffer(
      thingOfferResponseModel(),
      true,
      OfferStatus.SOLD_OUT,
      false,
      onOfferDeactivated
    )

    await user.click(
      screen.getByRole('button', { name: /^Voir les actions de l’offre/ })
    )
    await user.click(
      screen.getByRole('menuitem', { name: 'Désactiver l’offre' })
    )
    await user.click(screen.getByRole('button', { name: 'Désactiver l’offre' }))

    await waitFor(() =>
      expect(error).toHaveBeenCalledWith(
        'Une erreur est survenue lors de la mise en pause de l’offre'
      )
    )
    expect(onOfferDeactivated).not.toHaveBeenCalled()
  })
})
