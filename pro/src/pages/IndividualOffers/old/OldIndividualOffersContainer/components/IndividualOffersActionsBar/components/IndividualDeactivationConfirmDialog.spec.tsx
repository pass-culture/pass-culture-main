import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { renderWithProviders } from 'commons/utils/renderWithProviders'
import { axe } from 'vitest-axe'

import {
  type DeactivationConfirmDialogProps,
  IndividualDeactivationConfirmDialog,
} from './IndividualDeactivationConfirmDialog'

const renderDeactivationConfirmDialog = ({
  ...props
}: DeactivationConfirmDialogProps) => {
  return renderWithProviders(<IndividualDeactivationConfirmDialog {...props} />)
}

describe('DeactivationConfirmDialog', () => {
  const onCancelDialogMock = vi.fn()
  const onConfirmDialogMock = vi.fn()
  const props = {
    areAllOffersSelected: false,
    onCancel: onCancelDialogMock,
    isSingleOffer: false,
    onConfirm: onConfirmDialogMock,
    isDialogOpen: true,
  }

  it('should render without accessibility violations', async () => {
    const { container } = renderDeactivationConfirmDialog({
      ...props,
      isSingleOffer: true,
    })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should called onCancel button onclick', async () => {
    renderDeactivationConfirmDialog({
      ...props,
      isSingleOffer: true,
    })

    const onCancelButton = screen.getByText('Annuler')
    await userEvent.click(onCancelButton)
    expect(onCancelDialogMock).toHaveBeenCalled()
  })

  it('should called onConfirm button onclick', async () => {
    renderDeactivationConfirmDialog({
      ...props,
      isSingleOffer: true,
    })

    const onConfirmButton = screen.getByText('Désactiver l’offre')
    await userEvent.click(onConfirmButton)
    expect(onConfirmDialogMock).toHaveBeenCalled()
  })

  it('should render text for one offer', () => {
    renderDeactivationConfirmDialog({
      ...props,
      isSingleOffer: true,
    })

    expect(
      screen.getByRole('dialog', {
        name: 'Êtes-vous sûr de vouloir désactiver votre offre ?',
      })
    ).toBeInTheDocument()
    expect(
      screen.getByText(/Les réservations en cours restent valides/)
    ).toBeInTheDocument()
    expect(
      screen.getByText(/Vous pourrez la réactiver à tout moment/)
    ).toBeInTheDocument()
  })

  it('should render text for multiple offers', async () => {
    const { container } = renderDeactivationConfirmDialog(props)

    const dialog = screen.getByRole('dialog', {
      name: 'Êtes-vous sûr de vouloir désactiver ces offres ?',
    })
    expect(dialog).toHaveAccessibleDescription(
      'En désactivant ces offres, elles ne seront plus visibles ni réservables. Les réservations en cours restent valides. Vous pourrez les réactiver à tout moment depuis l’onglet « Archivées ».'
    )
    expect(
      screen.getByRole('button', { name: 'Désactiver les offres' })
    ).toBeInTheDocument()
    expect(await axe(container)).toHaveNoViolations()
  })
})
