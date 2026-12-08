import { screen } from '@testing-library/react'
import { FORMAT_DD_MM_YYYY } from 'commons/utils/date'
import { format } from 'date-fns'

import type {
  EventOfferResponseModel,
  ThingOfferResponseModel,
} from '@/apiClient/v1'
import { OfferStatus } from '@/apiClient/v1'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'
import { Table, TableVariant } from '@/ui-kit/Table/Table'

import { getIndividualOfferColumns } from './IndividualOfferColumns'

vi.mock('@/app/App/analytics/firebase', () => ({
  useAnalytics: () => ({ logEvent: vi.fn() }),
}))

const thingOffer = (
  overrides: Partial<ThingOfferResponseModel> = {}
): ThingOfferResponseModel => ({
  id: 123,
  name: 'Thing offer',
  isHeadlineOffer: false,
  remainingQuantity: 12,
  bookingsCount: 4,
  thumbUrl: null,
  productId: 123,
  ...overrides,
})

const eventOffer = (
  overrides: Partial<EventOfferResponseModel> = {}
): EventOfferResponseModel => ({
  id: 456,
  name: 'Event offer',
  isHeadlineOffer: false,
  remainingQuantity: 'unlimited',
  bookingsCount: 2,
  thumbUrl: null,
  firstBeginningDate: '2026-11-27',
  lastBeginningDate: null,
  location: null,
  productId: 123,
  ...overrides,
})

const renderOffer = (
  offer: ThingOfferResponseModel | EventOfferResponseModel,
  isThing: boolean,
  offerStatus: OfferStatus = OfferStatus.ACTIVE
) => {
  const columns = getIndividualOfferColumns({
    isThing,
    offerStatus,
    isReadOnly: true,
  })

  return renderWithProviders(
    <Table
      columns={columns}
      data={[offer]}
      isLoading={false}
      variant={TableVariant.COLLAPSE}
      noResult={{ message: '', onFilterReset: vi.fn() }}
      noData={{ hasNoData: false, message: { icon: '', title: '' } }}
    />,
    {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }),
        },
      },
    }
  )
}

describe('getIndividualOfferColumns', () => {
  it('shows thing columns, formatted values, and an edition link', () => {
    const offer = thingOffer({ remainingQuantity: 12345 })

    renderOffer(offer, true)

    expect(screen.getByRole('link', { name: 'Thing offer' })).toHaveAttribute(
      'href',
      '/offre/individuelle/123/visibilite'
    )
    expect(screen.getByRole('cell', { name: /12/ }).textContent).toBe('12 345')
    expect(screen.getByText('4')).toBeInTheDocument()
    expect(
      getIndividualOfferColumns({
        isThing: true,
        offerStatus: OfferStatus.ACTIVE,
        isReadOnly: true,
      }).map(({ id }) => id)
    ).toEqual(['name', 'stocks', 'bookingsCount'])
  })

  it('shows event location, date and unlimited stock', () => {
    renderOffer(eventOffer(), false)

    expect(screen.getByText('-')).toBeInTheDocument()
    expect(screen.getByText('Illimité')).toBeInTheDocument()
    expect(
      getIndividualOfferColumns({
        isThing: false,
        offerStatus: OfferStatus.ACTIVE,
        isReadOnly: true,
      }).map(({ id }) => id)
    ).toContain('address')
    expect(
      screen.getByText(format(new Date('2026-11-27'), FORMAT_DD_MM_YYYY))
    ).toBeInTheDocument()
  })

  it('shows event dates', () => {
    renderOffer({ ...eventOffer(), lastBeginningDate: '2027-11-27' }, false)

    const expectedDateStr = 'Du 27/11/2026 au 27/11/2027'
    expect(screen.getByText(expectedDateStr)).toBeInTheDocument()
  })

  it('links draft offers to creation and omits actions in read-only mode', () => {
    renderOffer(thingOffer(), true, OfferStatus.DRAFT)

    expect(screen.getByRole('link', { name: 'Thing offer' })).toHaveAttribute(
      'href',
      '/offre/individuelle/123/creation/description'
    )
    expect(
      getIndividualOfferColumns({
        isThing: true,
        offerStatus: OfferStatus.DRAFT,
      }).map(({ id }) => id)
    ).toContain('actions')
    expect(
      getIndividualOfferColumns({
        isThing: true,
        offerStatus: OfferStatus.DRAFT,
        isReadOnly: true,
      }).map(({ id }) => id)
    ).not.toContain('actions')
  })
})
