import { screen } from '@testing-library/react'
import { axe } from 'vitest-axe'

import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { CollectiveBudgetBanner } from './CollectiveBudgetBanner'

describe('CollectiveBudgetBanner', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('should display an accessible warning from January 2, 2027 in Paris', async () => {
    vi.spyOn(Date, 'now').mockReturnValue(
      new Date('2027-01-01T23:00:00Z').getTime()
    )
    const { container } = renderWithProviders(<CollectiveBudgetBanner />)

    expect(screen.getByRole('alert')).toHaveTextContent(
      'Part collective du pass Culture 2027'
    )
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Les réservations d’actions gratuites, les pré-réservations et les prises de contact avec ces établissements scolaires sont toujours possibles.'
    )
    expect(await axe(container)).toHaveNoViolations()
  })

  it('should not display the warning before January 2, 2027 in Paris', () => {
    vi.spyOn(Date, 'now').mockReturnValue(
      new Date('2027-01-01T22:59:59Z').getTime()
    )
    renderWithProviders(<CollectiveBudgetBanner />)

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
