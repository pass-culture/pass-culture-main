import { GET_THING_OFFER_QUERY_KEY } from 'commons/config/swrQueryKeys'
import type { FormFilters } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import type { SortTypes } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'

import {
  CreationMode,
  type getEventOffersData,
  type getThingOffersData,
  type OfferStatus,
} from 'apiClient/v1'

type SearchOffersQueryType = Pick<
  getThingOffersData | getEventOffersData,
  'query'
>
const searchOffersQuery = ({
  isThing,
  venueId,
  status,
  searchFilters,
  sortType,
  nextCursor = null,
}: {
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
      limit: nextCursor ? 10 : 3,
      orderByDesc: sortType === 'sort_desc',
    },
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
  isThing,
  sortType,
  status,
  searchFilters,
  nextCursor,
}: {
  isThing: boolean
  sortType: SortTypes
  status: OfferStatus
  searchFilters: FormFilters
  nextCursor?: string | null
}): (string | boolean)[] => {
  const isDigital = searchFilters.digital && !searchFilters.physical
  const isPhysical = searchFilters.physical && !searchFilters.digital

  const isManual = searchFilters.manual && !searchFilters.synchronized
  const isSynchronized = searchFilters.synchronized && !searchFilters.manual
  return [
    GET_THING_OFFER_QUERY_KEY,
    isThing,
    sortType,
    status,
    nextCursor ?? '',
    isDigital ? 'digital' : isPhysical ? 'physical' : 'all',
    isManual
      ? CreationMode.MANUAL
      : isSynchronized
        ? CreationMode.IMPORTED
        : 'all',
    searchFilters.startDate ? searchFilters.startDate : '',
    searchFilters.endDate ? searchFilters.endDate : '',
  ]
}

export const searchOffersQueryAndKey = ({
  venueId,
  isThing,
  sortType,
  status,
  searchFilters,
  nextCursor,
}: {
  venueId: number
  isThing: boolean
  sortType: SortTypes
  status: OfferStatus
  searchFilters: FormFilters
  nextCursor?: string | null
}) => {
  return {
    query: searchOffersQuery({
      isThing,
      venueId,
      status,
      searchFilters,
      sortType,
      nextCursor,
    }),
    key: searchOffersQueryKey({
      isThing,
      sortType,
      status,
      searchFilters,
      nextCursor,
    }),
  }
}
