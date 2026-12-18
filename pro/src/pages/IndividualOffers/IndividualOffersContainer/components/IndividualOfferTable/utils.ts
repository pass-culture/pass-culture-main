import {
  GET_OFFERS_COUNTS_QUERY_KEY,
  GET_THING_OFFER_QUERY_KEY,
} from 'commons/config/swrQueryKeys'
import type { FormFilters } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import type { SortTypes } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'

import {
  CreationMode,
  type getEventOffersData,
  type getOffersCountsData,
  type getThingOffersData,
  type OfferStatus,
} from 'apiClient/v1'

type SearchOffersQueryType = Pick<
  getThingOffersData | getEventOffersData,
  'query'
>
const searchOffersQuery = ({
  nameOrEan,
  isThing,
  venueId,
  status,
  searchFilters,
  sortType,
  nextCursor,
}: {
  nameOrEan: string | null
  isThing: boolean
  venueId: number
  status: OfferStatus
  searchFilters: FormFilters
  sortType: SortTypes
  nextCursor?: string | null
}): SearchOffersQueryType => {
  const request: SearchOffersQueryType = {
    query: {
      venueId,
      status,
      cursor: nextCursor ?? null,
      limit: nextCursor === undefined ? 3 : 10,
      orderByDesc: sortType === 'sort_desc',
    },
  }

  if (nameOrEan) {
    request.query.nameOrEan = nameOrEan
  }

  if (searchFilters.physical && !searchFilters.digital) {
    request.query.isDigital = false
  }
  if (searchFilters.digital && !searchFilters.physical) {
    request.query.isDigital = true
  }

  if (searchFilters.manual && !searchFilters.synchronized) {
    request.query.creationMode = CreationMode.MANUAL
  }
  if (searchFilters.synchronized && !searchFilters.manual) {
    request.query.creationMode = CreationMode.IMPORTED
  }

  if (!isThing && searchFilters.startDate) {
    ;(request as getEventOffersData).query.periodBeginningDate =
      searchFilters.startDate
  }
  if (!isThing && searchFilters.endDate) {
    ;(request as getEventOffersData).query.periodEndingDate =
      searchFilters.endDate
  }

  return request
}

const searchOffersQueryKey = ({
  nameOrEan,
  isThing,
  venueId,
  sortType,
  status,
  searchFilters,
  nextCursor,
}: {
  nameOrEan: string | null
  isThing: boolean
  venueId: number
  sortType: SortTypes
  status: OfferStatus
  searchFilters: FormFilters
  nextCursor?: string | null
}): (string | boolean | number)[] => {
  return [
    GET_THING_OFFER_QUERY_KEY,
    ...commonOffersKey({ nameOrEan, venueId, isThing, searchFilters }),
    sortType,
    status,
    nextCursor ?? '',
  ]
}

export const searchOffersQueryAndKey = ({
  nameOrEan,
  venueId,
  isThing,
  sortType,
  status,
  searchFilters,
  nextCursor,
}: {
  nameOrEan: string | null
  venueId: number
  isThing: boolean
  sortType: SortTypes
  status: OfferStatus
  searchFilters: FormFilters
  nextCursor?: string | null
}) => {
  return {
    query: searchOffersQuery({
      nameOrEan,
      isThing,
      venueId,
      status,
      searchFilters,
      sortType,
      nextCursor,
    }),
    key: searchOffersQueryKey({
      nameOrEan,
      isThing,
      venueId,
      sortType,
      status,
      searchFilters,
      nextCursor,
    }),
  }
}

type CountOffersQueryType = Pick<getOffersCountsData, 'query'>

const countOffersQuery = ({
  nameOrEan,
  isThing,
  venueId,
  searchFilters,
}: {
  nameOrEan: string | null
  isThing: boolean
  venueId: number
  searchFilters: FormFilters
}): CountOffersQueryType => {
  const request: CountOffersQueryType = {
    query: {
      venueId,
    },
  }

  if (nameOrEan) {
    request.query.nameOrEan = nameOrEan
  }

  if (searchFilters.physical && !searchFilters.digital) {
    request.query.isDigital = false
  }
  if (searchFilters.digital && !searchFilters.physical) {
    request.query.isDigital = true
  }

  if (searchFilters.manual && !searchFilters.synchronized) {
    request.query.creationMode = CreationMode.MANUAL
  }
  if (searchFilters.synchronized && !searchFilters.manual) {
    request.query.creationMode = CreationMode.IMPORTED
  }

  if (!isThing && searchFilters.startDate) {
    request.query.periodBeginningDate = searchFilters.startDate
  }
  if (!isThing && searchFilters.endDate) {
    request.query.periodEndingDate = searchFilters.endDate
  }

  return request
}

export const countOffersQueryAndKey = ({
  nameOrEan,
  isThing,
  venueId,
  searchFilters,
}: {
  nameOrEan: string | null
  isThing: boolean
  venueId: number
  searchFilters: FormFilters
}) => {
  return {
    key: [
      GET_OFFERS_COUNTS_QUERY_KEY,
      ...commonOffersKey({ nameOrEan, venueId, isThing, searchFilters }),
    ],
    query: countOffersQuery({
      nameOrEan,
      isThing,
      venueId,
      searchFilters,
    }),
  }
}

const commonOffersKey = ({
  nameOrEan,
  isThing,
  venueId,
  searchFilters,
}: {
  nameOrEan: string | null
  isThing: boolean
  venueId: number
  searchFilters: FormFilters
}) => {
  const isDigital = searchFilters.digital && !searchFilters.physical
  const isPhysical = searchFilters.physical && !searchFilters.digital

  const isManual = searchFilters.manual && !searchFilters.synchronized
  const isSynchronized = searchFilters.synchronized && !searchFilters.manual

  const physicalOrAll = isPhysical ? 'physical' : 'all'
  const synchronizedOrAll = isSynchronized ? CreationMode.IMPORTED : 'all'
  return [
    nameOrEan ?? '',
    venueId,
    isThing,
    isDigital ? 'digital' : physicalOrAll,
    isManual ? CreationMode.MANUAL : synchronizedOrAll,
    searchFilters.startDate ? searchFilters.startDate : '',
    searchFilters.endDate ? searchFilters.endDate : '',
  ]
}
