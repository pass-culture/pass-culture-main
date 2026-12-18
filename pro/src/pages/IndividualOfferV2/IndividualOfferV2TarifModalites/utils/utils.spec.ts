import {
  getIndividualOfferFactory,
  getOfferStockFactory,
  getStocksResponseFactory,
} from '@/commons/utils/factories/individualApiFactories'
import { makeGetVenueResponseModel } from '@/commons/utils/factories/venueFactories'

import { getInitialValues } from './utils'

describe('getInitialValues', () => {
  it('builds the form values from the offer, venue, and first stock', () => {
    const offer = getIndividualOfferFactory({
      bookingContact: 'contact@example.com',
      bookingEmail: 'booking@example.com',
      externalTicketOfficeUrl: 'https://example.com',
      location: null,
      withdrawalDetails: 'Informations pratiques',
    })
    const venue = makeGetVenueResponseModel({ id: 1 })
    const stock = getOfferStockFactory({
      bookingLimitDatetime: '2024-01-15T12:00:00.000Z',
      id: 42,
      price: 12,
      quantity: 5,
    })

    const result = getInitialValues({
      offer,
      venue,
      stocks: getStocksResponseFactory({ stocks: [stock] }),
    })

    expect(result).toMatchObject({
      accessibility: {
        audio: false,
        mental: false,
        motor: false,
        none: false,
        visual: false,
      },
      bookingContact: 'contact@example.com',
      bookingEmail: 'booking@example.com',
      bookingLimitDatetime: '2024-01-15',
      hasBookingLimit: true,
      externalTicketOfficeUrl: 'https://example.com',
      id: 42,
      offerId: offer.id,
      price: 12,
      quantity: 5,
      withdrawalDetails: 'Informations pratiques',
    })
    expect(result.location).toMatchObject({
      city: venue.location.city,
      isVenueLocation: true,
      offerLocation: venue.location.id.toString(),
    })
  })

  it('uses empty stock values and converts euros to Pacific francs for Caledonian venues', () => {
    const offer = getIndividualOfferFactory({ location: null })
    const venue = makeGetVenueResponseModel({
      id: 2,
      isCaledonian: true,
    })

    const result = getInitialValues({
      offer,
      venue,
      stocks: getStocksResponseFactory({
        stocks: [getOfferStockFactory({ price: 8.38 })],
      }),
    })

    expect(result).toMatchObject({
      bookingLimitDatetime: '2021-09-15',
      price: 1000,
      quantity: 18,
    })
  })

  it('provides editable stock defaults when no stock has loaded', () => {
    const result = getInitialValues({
      offer: getIndividualOfferFactory({ location: null }),
      venue: makeGetVenueResponseModel({ id: 3 }),
    })

    expect(result).toMatchObject({
      bookingLimitDatetime: null,
      hasBookingLimit: false,
      price: undefined,
      quantity: null,
    })
  })
})
