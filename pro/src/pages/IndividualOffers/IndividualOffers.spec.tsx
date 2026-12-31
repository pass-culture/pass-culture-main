import { screen, waitFor } from '@testing-library/react'
import { IndividualOffers } from 'pages/IndividualOffers/IndividualOffers'

import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'
import { renderWithProviders } from '@/commons/utils/renderWithProviders'

import { api } from 'apiClient/api'

const count = (total: number) => ({
  total,
  totalIsCapped: false,
  countByStatusGroup: null,
})
const emptyResponse = {
  offers: [],
  nextCursor: null,
  total: 0,
  totalIsCapped: false,
}
describe('IndividualOffers', () => {
  it('should render', async () => {
    vi.spyOn(api, 'getOffersCounts').mockResolvedValue({
      things: count(1),
      events: count(1),
    })
    vi.spyOn(api, 'listThingOffers').mockResolvedValue(emptyResponse)
    vi.spyOn(api, 'listEventOffers').mockResolvedValue(emptyResponse)
    vi.spyOn(api, 'getVenueHeadlineOffer').mockRejectedValue({ status: 404 })
    renderWithProviders(<IndividualOffers />, {
      storeOverrides: {
        user: {
          selectedPartnerVenue: makeGetVenueResponseModel({ id: 17 }),
        },
      },
    })

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Offres individuelles' })
      ).toBeVisible()
    })
  })
})
