import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import fileDrawerImage from './assets/file-drawer.webp'
import { IndividualOfferDeactivationDialog } from './IndividualOfferDeactivationDialog'

describe('IndividualOfferDeactivationDialog', () => {
  it('should display an accessible confirmation with the supplied illustration', async () => {
    const { container } = renderWithProviders(
      <IndividualOfferDeactivationDialog
        isOpen
        onClose={vi.fn()}
        onConfirm={vi.fn()}
      />
    )

    const dialog = screen.getByRole('dialog', {
      name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
    })
    expect(dialog).toHaveAccessibleDescription(
      'En désactivant votre offre, elle ne sera plus visible ni réservable. Les réservations en cours restent valides. Vous pourrez la réactiver à tout moment depuis l’onglet « Archivées ».'
    )
    expect(dialog.querySelector('img')).toHaveAttribute('src', fileDrawerImage)
    expect(await axe(container)).toHaveNoViolations()
  })

  it('should display the same illustration for multiple offers', () => {
    renderWithProviders(
      <IndividualOfferDeactivationDialog
        isOpen
        isMultiple
        onClose={vi.fn()}
        onConfirm={vi.fn()}
      />
    )

    const dialog = screen.getByRole('dialog', {
      name: 'Êtes-vous sûr de vouloir désactiver ces offres ?',
    })
    expect(dialog.querySelector('img')).toHaveAttribute('src', fileDrawerImage)
  })

  it('should call the appropriate action when the user cancels or confirms', async () => {
    const onClose = vi.fn()
    const onConfirm = vi.fn()
    const user = userEvent.setup()
    renderWithProviders(
      <IndividualOfferDeactivationDialog
        isOpen
        onClose={onClose}
        onConfirm={onConfirm}
      />
    )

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
