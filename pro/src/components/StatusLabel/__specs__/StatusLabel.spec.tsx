import { screen } from '@testing-library/react'

import { OfferStatus } from '@/apiClient/v1'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { StatusLabel } from '../StatusLabel'

const renderStatusLabel = (status: OfferStatus, features?: string[]) => {
  return renderWithProviders(<StatusLabel status={status} />, { features })
}

describe('StatusLabel', () => {
  it('should display "expirée" if offer is expired', () => {
    renderStatusLabel(OfferStatus.EXPIRED)
    expect(screen.getByText('Expirée')).toBeInTheDocument()
  })
  it('should display "publiée" if offer is active', () => {
    renderStatusLabel(OfferStatus.ACTIVE)
    expect(screen.getByText('Publiée')).toBeInTheDocument()
  })
  it('should display draft status label if offer is active', () => {
    renderStatusLabel(OfferStatus.DRAFT)
    expect(screen.getByText('Brouillon')).toBeInTheDocument()
  })
  it('should display "désactivée" if offer is inactive', () => {
    renderStatusLabel(OfferStatus.INACTIVE)
    expect(screen.getByText('Désactivée')).toBeInTheDocument()
  })
  it('should display "en attente" if offer is pending', () => {
    renderStatusLabel(OfferStatus.PENDING)
    expect(screen.getByText('En instruction')).toBeInTheDocument()
  })
  it('should display "refusée" if offer is rejected', () => {
    renderStatusLabel(OfferStatus.REJECTED)
    expect(screen.getByText('Non conforme')).toBeInTheDocument()
  })
  it('should display "épuisée" if offer is sold out', () => {
    renderStatusLabel(OfferStatus.SOLD_OUT)
    expect(screen.getByText('Épuisée')).toBeInTheDocument()
  })
  it('should display "programmée" if offer is scheduled', () => {
    renderStatusLabel(OfferStatus.SCHEDULED)
    expect(screen.getByText('Programmée')).toBeInTheDocument()
  })
  it('should display "publiée" if offer is published', () => {
    renderStatusLabel(OfferStatus.PUBLISHED)
    expect(screen.getByText('Publiée')).toBeInTheDocument()
  })
  it('should display the original name of the status if it does not exist in the preset list', () => {
    renderStatusLabel('TEST FAKE STATUS' as OfferStatus)
    expect(screen.getByText('TEST FAKE STATUS')).toBeInTheDocument()
  })
})
