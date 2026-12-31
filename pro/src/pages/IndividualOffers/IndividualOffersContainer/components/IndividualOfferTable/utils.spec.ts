import {
  GET_OFFERS_COUNTS_QUERY_KEY,
  GET_THING_OFFER_QUERY_KEY,
} from 'commons/config/swrQueryKeys'

import { CreationMode, OfferStatus } from 'apiClient/v1'
import { DEFAULT_SEARCH_FILTERS } from '../IndividualOffersFilters/IndividualOffersFilters'
import { countOffersQueryAndKey, searchOffersQueryAndKey } from './utils'

const searchBase = {
  nameOrEan: null,
  venueId: 1,
  isThing: false,
  sortType: 'sort_asc' as const,
  status: OfferStatus.ACTIVE,
  searchFilters: DEFAULT_SEARCH_FILTERS,
}

describe('searchOffersQueryAndKey', () => {
  it('should build default query and key', () => {
    const { query, key } = searchOffersQueryAndKey(searchBase)

    expect(query).toEqual({
      query: {
        venueId: 1,
        status: OfferStatus.ACTIVE,
        cursor: null,
        limit: 3,
        orderByDesc: false,
      },
    })
    expect(key).toEqual([
      GET_THING_OFFER_QUERY_KEY,
      '',
      1,
      false,
      'all',
      'all',
      '',
      '',
      'sort_asc',
      OfferStatus.ACTIVE,
      '',
    ])
  })

  it('should use cursor, limit 10 and desc order', () => {
    const { query, key } = searchOffersQueryAndKey({
      ...searchBase,
      sortType: 'sort_desc',
      nextCursor: 'abc',
    })

    expect(query.query).toMatchObject({
      cursor: 'abc',
      limit: 10,
      orderByDesc: true,
    })
    expect(key[key.length - 1]).toBe('abc')
  })

  it('should add nameOrEan when provided', () => {
    const { query, key } = searchOffersQueryAndKey({
      ...searchBase,
      nameOrEan: 'foo',
    })

    expect(query.query.nameOrEan).toBe('foo')
    expect(key[1]).toBe('foo')
  })

  it.each([
    [{ physical: true, digital: false }, false, 'physical'],
    [{ physical: false, digital: true }, true, 'digital'],
  ])('should set isDigital for %j', (filters, isDigital, keyPart) => {
    const { query, key } = searchOffersQueryAndKey({
      ...searchBase,
      searchFilters: { ...DEFAULT_SEARCH_FILTERS, ...filters },
    })

    expect(query.query.isDigital).toBe(isDigital)
    expect(key[4]).toBe(keyPart)
  })

  it('should not set isDigital when both or none are selected', () => {
    const { query, key } = searchOffersQueryAndKey({
      ...searchBase,
      searchFilters: {
        ...DEFAULT_SEARCH_FILTERS,
        physical: true,
        digital: true,
      },
    })

    expect(query.query).not.toHaveProperty('isDigital')
    expect(key[4]).toBe('all')
  })

  it.each([
    [{ manual: true, synchronized: false }, CreationMode.MANUAL],
    [{ manual: false, synchronized: true }, CreationMode.IMPORTED],
  ])('should set creationMode for %j', (filters, mode) => {
    const { query, key } = searchOffersQueryAndKey({
      ...searchBase,
      searchFilters: { ...DEFAULT_SEARCH_FILTERS, ...filters },
    })

    expect(query.query.creationMode).toBe(mode)
    expect(key[5]).toBe(mode)
  })

  it('should not set creationMode when both are selected', () => {
    const { query, key } = searchOffersQueryAndKey({
      ...searchBase,
      searchFilters: {
        ...DEFAULT_SEARCH_FILTERS,
        manual: true,
        synchronized: true,
      },
    })

    expect(query.query).not.toHaveProperty('creationMode')
    expect(key[5]).toBe('all')
  })

  it('should add dates for events only', () => {
    const searchFilters = {
      ...DEFAULT_SEARCH_FILTERS,
      startDate: '2025-01-01',
      endDate: '2025-02-01',
    }

    const event = searchOffersQueryAndKey({ ...searchBase, searchFilters })
    expect(event.query.query).toMatchObject({
      periodBeginningDate: '2025-01-01',
      periodEndingDate: '2025-02-01',
    })
    expect(event.key.slice(6, 8)).toEqual(['2025-01-01', '2025-02-01'])

    const thing = searchOffersQueryAndKey({
      ...searchBase,
      isThing: true,
      searchFilters,
    })
    expect(thing.query.query).not.toHaveProperty('periodBeginningDate')
    expect(thing.query.query).not.toHaveProperty('periodEndingDate')
  })
})

describe('countOffersQueryAndKey', () => {
  const countBase = {
    nameOrEan: null,
    venueId: 2,
    isThing: false,
    searchFilters: DEFAULT_SEARCH_FILTERS,
  }

  it('should build default query and key', () => {
    const { query, key } = countOffersQueryAndKey(countBase)

    expect(query).toEqual({ query: { venueId: 2 } })
    expect(key).toEqual([
      GET_OFFERS_COUNTS_QUERY_KEY,
      '',
      2,
      false,
      'all',
      'all',
      '',
      '',
    ])
  })

  it('should apply name, digital, creation mode and dates', () => {
    const { query, key } = countOffersQueryAndKey({
      ...countBase,
      nameOrEan: 'bar',
      searchFilters: {
        physical: false,
        digital: true,
        manual: false,
        synchronized: true,
        startDate: '2025-01-01',
        endDate: '2025-02-01',
      },
    })

    expect(query.query).toEqual({
      venueId: 2,
      nameOrEan: 'bar',
      isDigital: true,
      creationMode: CreationMode.IMPORTED,
      periodBeginningDate: '2025-01-01',
      periodEndingDate: '2025-02-01',
    })
    expect(key).toEqual([
      GET_OFFERS_COUNTS_QUERY_KEY,
      'bar',
      2,
      false,
      'digital',
      CreationMode.IMPORTED,
      '2025-01-01',
      '2025-02-01',
    ])
  })

  it('should set physical and manual, ignoring dates for things', () => {
    const { query } = countOffersQueryAndKey({
      ...countBase,
      isThing: true,
      searchFilters: {
        physical: true,
        digital: false,
        manual: true,
        synchronized: false,
        startDate: '2025-01-01',
        endDate: '2025-02-01',
      },
    })

    expect(query.query).toEqual({
      venueId: 2,
      isDigital: false,
      creationMode: CreationMode.MANUAL,
    })
  })
})
