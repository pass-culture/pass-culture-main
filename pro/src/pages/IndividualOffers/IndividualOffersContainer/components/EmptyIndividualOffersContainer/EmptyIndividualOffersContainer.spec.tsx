import { render, screen } from '@testing-library/react'
import { axe } from 'vitest-axe'

import { OfferStatus } from '@/apiClient/v1'

import { EmptyIndividualOffersContainer } from './EmptyIndividualOffersContainer'

describe('EmptyIndividualOffersContainer', () => {
  it.each([
    [OfferStatus.PUBLISHED, 'publiée'],
    [OfferStatus.SOLD_OUT, 'publiée'],
    [OfferStatus.ACTIVE, 'publiée'],
    [OfferStatus.SCHEDULED, 'en attente'],
    [OfferStatus.PENDING, 'en attente'],
    [OfferStatus.DRAFT, 'en attente'],
    [OfferStatus.EXPIRED, 'archivée'],
    [OfferStatus.REJECTED, 'archivée'],
    [OfferStatus.INACTIVE, 'archivée'],
  ])('shows the empty message for %s offers', async (offerStatus, label) => {
    const { container } = render(
      <EmptyIndividualOffersContainer
        imgSrc="/empty.svg"
        offerStatus={offerStatus}
      />
    )
    expect(await axe(container)).toHaveNoViolations()

    expect(
      screen.getByText(`Aucune offre ${label} pour l'instant`)
    ).toBeInTheDocument()
  })
})
