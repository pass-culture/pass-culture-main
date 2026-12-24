import { screen } from '@testing-library/react'

import { CollectiveOfferDisplayedStatus } from '@/apiClient/v1'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { CollectiveStatusLabel } from './CollectiveStatusLabel'

interface TestCaseProps {
  displayedStatus: CollectiveOfferDisplayedStatus
  expectedLabel: string
}

describe('CollectiveStatusLabel', () => {
  const testCases: TestCaseProps[] = [
    {
      displayedStatus: CollectiveOfferDisplayedStatus.UNDER_REVIEW,
      expectedLabel: 'En instruction',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.REJECTED,
      expectedLabel: 'Non conforme',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.HIDDEN,
      expectedLabel: 'En pause',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.PUBLISHED,
      expectedLabel: 'Publiée',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.PREBOOKED,
      expectedLabel: 'Préréservée',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.BOOKED,
      expectedLabel: 'Réservée',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.EXPIRED,
      expectedLabel: 'Expirée',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.ARCHIVED,
      expectedLabel: 'Archivée',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.DRAFT,
      expectedLabel: 'Brouillon',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.ENDED,
      expectedLabel: 'Terminée',
    },
    {
      displayedStatus: CollectiveOfferDisplayedStatus.REIMBURSED,
      expectedLabel: 'Remboursée',
    },
  ]

  it.each(testCases)(
    'should render %s status',
    ({ displayedStatus, expectedLabel }: TestCaseProps) => {
      renderWithProviders(
        <CollectiveStatusLabel offerDisplayedStatus={displayedStatus} />
      )
      expect(screen.getByText(expectedLabel)).toBeInTheDocument()
    }
  )
})
