import { screen, within } from '@testing-library/react'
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
    nbSelectedOffers: 3,
    onConfirm: onConfirmDialogMock,
    isDialogOpen: true,
  }

  it('should render without accessibility violations', async () => {
    const { container } = renderDeactivationConfirmDialog({
      ...props,
      nbSelectedOffers: 1,
    })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should called onCancel button onclick', async () => {
    renderDeactivationConfirmDialog({
      ...props,
      nbSelectedOffers: 1,
    })

    const onCancelButton = screen.getByText('Annuler')
    await userEvent.click(onCancelButton)
    expect(onCancelDialogMock).toHaveBeenCalled()
  })

  it('should called onConfirm button onclick', async () => {
    renderDeactivationConfirmDialog({
      ...props,
      nbSelectedOffers: 1,
    })

    const onConfirmButton = screen.getByText('Désactiver l’offre')
    await userEvent.click(onConfirmButton)
    expect(onConfirmDialogMock).toHaveBeenCalled()
  })

  it('should render text for one offer', () => {
    renderDeactivationConfirmDialog({
      ...props,
      nbSelectedOffers: 1,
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
      name: 'Vous avez sélectionné 3 offres. Êtes-vous sûr de vouloir désactiver ces offres ?',
    })
    expect(
      within(dialog).getByText(
        'En désactivant ces offres, elles ne seront plus visibles ni réservables. Les réservations en cours restent valides.'
      )
    ).toBeVisible()
    expect(
      within(dialog).getByText(
        'Vous pourrez les réactiver à tout moment depuis votre liste d’offres.'
      )
    ).toBeVisible()
    expect(
      screen.getByRole('button', { name: 'Désactiver les offres' })
    ).toBeInTheDocument()
    expect(await axe(container)).toHaveNoViolations()
  })
})
