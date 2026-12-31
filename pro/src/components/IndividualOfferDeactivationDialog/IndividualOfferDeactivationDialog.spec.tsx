import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ComponentProps } from 'react'
import { axe } from 'vitest-axe'

import {
  type RenderWithProvidersOptions,
  renderWithProviders,
} from '@/commons/utils/renderWithProviders'
import fileDrawerImage from '@/design-system/assets/file-drawer.webp'

import { IndividualOfferDeactivationDialog } from './IndividualOfferDeactivationDialog'

const renderIndividualOfferDeactivationDialog = (
  props: Partial<ComponentProps<typeof IndividualOfferDeactivationDialog>> = {},
  options?: RenderWithProvidersOptions
) =>
  renderWithProviders(
    <IndividualOfferDeactivationDialog
      isOpen
      onClose={vi.fn()}
      onConfirm={vi.fn()}
      {...props}
    />,
    options
  )

describe('IndividualOfferDeactivationDialog', () => {
  it('should display an accessible confirmation with the supplied illustration', async () => {
    const { container } = renderIndividualOfferDeactivationDialog()

    const dialog = screen.getByRole('dialog', {
      name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
    })
    expect(
      within(dialog).getByText(
        'En désactivant votre offre, elle ne sera plus visible ni réservable. Les réservations en cours restent valides.'
      )
    ).toBeVisible()
    expect(
      within(dialog).getByText(
        'Vous pourrez la réactiver à tout moment depuis votre liste d’offres.'
      )
    ).toBeVisible()
    expect(dialog.querySelector('img')).toHaveAttribute('src', fileDrawerImage)
    expect(await axe(container)).toHaveNoViolations()
  })

  it.each([
    [
      false,
      false,
      'Vous pourrez la réactiver à tout moment depuis votre liste d’offres.',
    ],
    [
      false,
      true,
      'Vous pourrez les réactiver à tout moment depuis votre liste d’offres.',
    ],
    [
      true,
      false,
      'Vous pourrez la réactiver à tout moment depuis l’onglet « Archivées ».',
    ],
    [
      true,
      true,
      'Vous pourrez les réactiver à tout moment depuis l’onglet « Archivées ».',
    ],
  ])(
    'should describe reactivation with V2 enabled: %s and multiple offers: %s',
    (isV2Enabled, isMultiple, expectedMessage) => {
      renderIndividualOfferDeactivationDialog(
        { offerCount: isMultiple ? 2 : 1 },
        { features: isV2Enabled ? ['WIP_INDIVIDUAL_OFFERS_LIST_V2'] : [] }
      )

      expect(
        within(screen.getByRole('dialog')).getByText(expectedMessage)
      ).toBeVisible()
    }
  )

  it('should display the number of selected offers when there are several', () => {
    renderIndividualOfferDeactivationDialog({ offerCount: 5 })

    expect(
      screen.getByRole('dialog', {
        name: 'Vous avez sélectionné 5 offres. Êtes-vous sûr de vouloir désactiver ces offres ?',
      })
    ).toBeInTheDocument()
  })

  it('should display the same illustration for multiple offers', () => {
    renderIndividualOfferDeactivationDialog({ offerCount: 2 })

    const dialog = screen.getByRole('dialog', {
      name: 'Vous avez sélectionné 2 offres. Êtes-vous sûr de vouloir désactiver ces offres ?',
    })
    expect(dialog.querySelector('img')).toHaveAttribute('src', fileDrawerImage)
  })

  it('should call the appropriate action when the user cancels or confirms', async () => {
    const onClose = vi.fn()
    const onConfirm = vi.fn()
    const user = userEvent.setup()
    renderIndividualOfferDeactivationDialog({ onClose, onConfirm })

    const dialog = screen.getByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Annuler' }))
    expect(onClose).toHaveBeenCalledOnce()
    expect(onConfirm).not.toHaveBeenCalled()

    await user.click(
      within(dialog).getByRole('button', { name: 'Désactiver l’offre' })
    )
    expect(onConfirm).toHaveBeenCalledOnce()
  })
})
