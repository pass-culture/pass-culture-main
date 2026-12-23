import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import { vi } from 'vitest'

import * as useAnalytics from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { Header } from './Header'

describe('Header', () => {
  it('should show "Espace administration" button when isAdminArea is false', () => {
    renderWithProviders(<Header />)
    expect(
      screen.getByRole('link', { name: 'Espace administration' })
    ).toHaveAttribute('href', '/administration/gestion-financiere')
  })

  it('should show "Revenir à l’Espace partenaire" button when isAdminArea is true', () => {
    renderWithProviders(<Header isAdminArea />)
    expect(
      screen.getByRole('link', { name: 'Revenir à l’Espace partenaire' })
    ).toHaveAttribute('href', '/accueil')
  })

  it('should hide "Espace administration" button when hideAdminButton is true', () => {
    renderWithProviders(<Header hideAdminButton />)

    expect(
      screen.queryByRole('link', { name: 'Espace administration' })
    ).toBeFalsy()
  })

  it('should show a link to the partner space homepage only when asked for', () => {
    const { unmount } = renderWithProviders(<Header hideAdminButton />)
    expect(
      screen.queryByRole('link', { name: 'Revenir à l’Espace partenaire' })
    ).not.toBeInTheDocument()
    unmount()

    renderWithProviders(<Header hideAdminButton showBackToPartnerSpaceButton />)
    expect(
      screen.getByRole('link', { name: 'Revenir à l’Espace partenaire' })
    ).toHaveAttribute('href', '/accueil')
  })

  describe('logEvents', () => {
    const mockLogEvent = vi.fn()
    beforeEach(() => {
      vi.spyOn(useAnalytics, 'useAnalytics').mockImplementation(() => ({
        logEvent: mockLogEvent,
      }))
    })

    it('should track "Espace administration" button click', async () => {
      const user = userEvent.setup()
      renderWithProviders(<Header />)
      await user.click(
        screen.getByRole('link', { name: 'Espace administration' })
      )
      expect(mockLogEvent).toHaveBeenCalledWith(
        Events.CLICKED_HEADER_ADMIN_BUTTON
      )
    })

    it('should NOT track "Revenir à l’Espace partenaire" button click', async () => {
      const user = userEvent.setup()
      renderWithProviders(<Header isAdminArea />)
      await user.click(
        screen.getByRole('link', { name: 'Revenir à l’Espace partenaire' })
      )
      expect(mockLogEvent).not.toHaveBeenCalled()
    })
  })
})
