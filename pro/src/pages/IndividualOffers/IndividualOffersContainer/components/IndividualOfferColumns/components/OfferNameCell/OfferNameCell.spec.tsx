import { screen } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'
import {
  Events,
  INDIVIDUAL_OFFERS_NAVIGATION_SOURCE,
} from 'commons/core/FirebaseEvents/constants'
import { thingOfferResponseModel } from 'commons/utils/factories/individualApiFactories'
import { makeGetVenueResponseModel } from 'commons/utils/factories/venueFactories'
import {
  type RenderWithProvidersOptions,
  renderWithProviders,
} from 'commons/utils/renderWithProviders'
import { axe } from 'vitest-axe'

import { OfferNameCell, type OfferNameCellProps } from './OfferNameCell'

const mockLogEvent = vi.fn()
vi.mock('@/app/App/analytics/firebase', () => ({
  useAnalytics: () => ({ logEvent: mockLogEvent }),
}))

const renderOfferNameCell = (
  props: OfferNameCellProps,
  options?: RenderWithProvidersOptions
) =>
  renderWithProviders(
    <table>
      <tbody>
        <tr>
          <td>
            <OfferNameCell {...props} />
          </td>
        </tr>
      </tbody>
    </table>,
    {
      initialRouterEntries: ['/offres'],
      storeOverrides: {
        user: { selectedPartnerVenue: makeGetVenueResponseModel({ id: 1 }) },
      },
      ...options,
    }
  )

describe('OfferNameCell', () => {
  it('should render without accessibility violations', async () => {
    const offer = thingOfferResponseModel({
      id: 123,
      name: 'Offre nom',
    })
    const { container } = renderOfferNameCell({
      offer,
      offerLink: '/offre/123',
    })

    expect(await axe(container)).toHaveNoViolations()
  })

  it('should log title source tracker on whole row redirection', async () => {
    const offer = thingOfferResponseModel({
      id: 123,
      name: 'Offre nom',
    })

    renderOfferNameCell({
      offer,
      offerLink: '/offre/123',
    })

    await userEvent.click(
      document.querySelector('.title-column-thumb') as HTMLElement
    )
    expect(mockLogEvent).toHaveBeenCalledWith(
      Events.CLICKED_OFFER_FORM_NAVIGATION,
      {
        used: INDIVIDUAL_OFFERS_NAVIGATION_SOURCE.TITLE_LINK,
        offerId: 123,
      }
    )

    await userEvent.click(screen.getByText('Offre nom'))
    expect(mockLogEvent).toHaveBeenCalledWith(
      Events.CLICKED_OFFER_FORM_NAVIGATION,
      {
        used: INDIVIDUAL_OFFERS_NAVIGATION_SOURCE.TITLE_LINK,
        offerId: 123,
      }
    )
  })
})
