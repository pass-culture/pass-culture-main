import { describe, expect, it } from 'vitest'

import { getIndividualOfferFactory } from '@/commons/utils/factories/individualApiFactories'
import { makeLocationFormValues } from '@/pages/IndividualOffer/IndividualOfferLocation/commons/__mocks__/makeLocationFormValues'

import { serializeOffer, serializeStocks } from './serializers'

describe('serializeOffer', () => {
  it('serializes offer fields without sending accessibility values', () => {
    const offer = getIndividualOfferFactory()
    const formValues = {
      ...makeLocationFormValues({
        location: {
          isVenueLocation: false,
          city: 'Paris',
          postalCode: '75001',
          street: '1 rue de Rivoli',
          latitude: '48.8566',
          longitude: '2.3522',
        },
        url: 'https://example.com',
      }),
      location: {
        isVenueLocation: false,
        city: 'Paris',
        postalCode: '75001',
        street: '1 rue de Rivoli',
        latitude: '48.8566',
        longitude: '2.3522',
        banId: null,
        inseeCode: null,
        isManualEdition: false,
        label: null,
      },
      bookingContact: 'contact@example.com',
      bookingEmail: 'booking@example.com',
      externalTicketOfficeUrl: 'https://tickets.example.com',
      withdrawalDetails: 'Retrait au guichet',
      audioDisabilityCompliant: true,
      mentalDisabilityCompliant: true,
      motorDisabilityCompliant: true,
      visualDisabilityCompliant: true,
    }

    const result = serializeOffer(offer, formValues, true)

    expect(result).toEqual({
      location: {
        isVenueLocation: false,
        banId: null,
        city: 'Paris',
        inseeCode: null,
        isManualEdition: false,
        label: null,
        latitude: '48.8566',
        longitude: '2.3522',
        postalCode: '75001',
        street: '1 rue de Rivoli',
      },
      url: 'https://example.com',
      bookingContact: 'contact@example.com',
      bookingEmail: 'booking@example.com',
      externalTicketOfficeUrl: 'https://tickets.example.com',
      withdrawalDetails: 'Retrait au guichet',
    })
  })

  it('clears notification email when notifications are disabled', () => {
    const result = serializeOffer(
      getIndividualOfferFactory(),
      {
        ...makeLocationFormValues({ location: null, url: null }),
        bookingContact: null,
        bookingEmail: 'booking@example.com',
        externalTicketOfficeUrl: '',
        withdrawalDetails: null,
      },
      false
    )

    expect(result).toMatchObject({
      bookingEmail: null,
      externalTicketOfficeUrl: null,
      withdrawalDetails: null,
    })
    expect(result).not.toHaveProperty('audioDisabilityCompliant')
    expect(result).not.toHaveProperty('mentalDisabilityCompliant')
    expect(result).not.toHaveProperty('motorDisabilityCompliant')
    expect(result).not.toHaveProperty('visualDisabilityCompliant')
  })
})

describe('serializeStocks', () => {
  it('serializes a stock with a local booking deadline', () => {
    expect(
      serializeStocks(
        {
          id: 12,
          price: 10,
          quantity: 5,
          bookingLimitDatetime: '2022-10-26',
        },
        42,
        '75',
        true,
        false
      )
    ).toEqual({
      stocks: [
        {
          id: 12,
          offerId: 42,
          price: 10,
          quantity: 5,
          bookingLimitDatetime: '2022-10-26T21:59:59Z',
        },
      ],
    })
  })

  it('clears a disabled booking deadline and preserves an unlimited stock', () => {
    expect(
      serializeStocks(
        { price: 0, quantity: null, bookingLimitDatetime: '2022-10-26' },
        42,
        '75',
        false,
        false
      )
    ).toEqual({
      stocks: [
        {
          id: undefined,
          offerId: 42,
          price: 0,
          quantity: null,
          bookingLimitDatetime: null,
        },
      ],
    })
  })

  it('converts Pacific francs to euros', () => {
    expect(
      serializeStocks({ price: 1000, quantity: 0 }, 42, '988', false, true)
        .stocks[0].price
    ).toBe(8.38)
  })
})
