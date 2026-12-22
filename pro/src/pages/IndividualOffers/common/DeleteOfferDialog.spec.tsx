import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { axe } from 'vitest-axe'

import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import trashImage from '@/design-system/assets/trash.webp'

import { DeleteOfferDialog } from './DeleteOfferDialog'

describe('DeleteOfferDialog', () => {
  it('should display an accessible warning and the supplied illustration', async () => {
    const { container } = renderWithProviders(
      <DeleteOfferDialog isOpen onClose={vi.fn()} onConfirm={vi.fn()} />
    )

    const dialog = screen.getByRole('dialog', {
      name: 'Êtes-vous sûr de vouloir supprimer votre offre brouillon ?',
    })
    expect(
      within(dialog).getByText(
        'Dans ce cas, elle sera définitivement supprimée de votre espace. Cette action est irréversible.'
      )
    ).toBeVisible()
    expect(dialog.querySelector('img')).toHaveAttribute('src', trashImage)
    expect(
      within(dialog).getByRole('button', { name: 'Supprimer cette offre' })
    ).toHaveClass('btn-danger')
    expect(await axe(container)).toHaveNoViolations()
  })

  it('should call the appropriate action when cancelled or confirmed', async () => {
    const onClose = vi.fn()
    const onConfirm = vi.fn()
    const user = userEvent.setup()
    renderWithProviders(
      <DeleteOfferDialog isOpen onClose={onClose} onConfirm={onConfirm} />
    )

    await user.click(screen.getByRole('button', { name: 'Annuler' }))
    expect(onClose).toHaveBeenCalledOnce()
    expect(onConfirm).not.toHaveBeenCalled()
    await user.click(
      screen.getByRole('button', { name: 'Supprimer cette offre' })
    )
    expect(onConfirm).toHaveBeenCalledOnce()
  })

  it('should show the count and plural warning for multiple drafts', async () => {
    const { container } = renderWithProviders(
      <DeleteOfferDialog
        isOpen
        offerCount={32}
        onClose={vi.fn()}
        onConfirm={vi.fn()}
      />
    )

    const dialog = screen.getByRole('dialog', {
      name: 'Vous avez sélectionné 32 brouillons. Êtes-vous sûr de vouloir supprimer ces offres ?',
    })
    expect(
      within(dialog).getByText(
        'Dans ce cas, elles seront définitivement supprimées de votre espace. Cette action est irréversible.'
      )
    ).toBeVisible()
    expect(dialog.querySelector('img')).toHaveAttribute('src', trashImage)
    expect(
      within(dialog).getByRole('button', { name: 'Supprimer ces offres' })
    ).toHaveClass('btn-danger')
    expect(await axe(container)).toHaveNoViolations()
  })
})
