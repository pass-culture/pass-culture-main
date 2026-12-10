import { GET_THING_OFFER_QUERY_KEY } from 'commons/config/swrQueryKeys'
import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { EmptyIndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/components/EmptyIndividualOffersContainer/EmptyIndividualOffersContainer'
import type { SortTypes } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'
import useSWR from 'swr'

import { api } from 'apiClient/api'
import { OfferStatus, type OffersCountsResponseModel } from 'apiClient/v1'
import pendingImage from '../../assets/CalendarEmptyBox.png'
import { IndividualOfferTable } from './IndividualOfferTable'

type PublishedIndividualOffersContainerProps = {
  isThing: boolean
  counts: OffersCountsResponseModel
  searchButtonId: string
  sortType: SortTypes
}

export const PendingOffersTables = ({
  isThing,
  counts,
  searchButtonId,
  sortType,
}: PublishedIndividualOffersContainerProps): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const apiCall = isThing ? api.listThingOffers : api.listEventOffers
  const { data: initialScheduledOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, sortType, OfferStatus.SCHEDULED, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.SCHEDULED,
          limit: 3,
          orderByDesc: sortType === 'sort_desc',
        },
      })
  )

  const { data: initialDraftOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, sortType, OfferStatus.DRAFT, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.DRAFT,
          limit: 3,
          orderByDesc: sortType === 'sort_desc',
        },
      })
  )

  const { data: initialPendingOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, sortType, OfferStatus.PENDING, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.PENDING,
          limit: 3,
          orderByDesc: sortType === 'sort_desc',
        },
      })
  )

  if (
    (isThing && counts.things.total === 0) ||
    (!isThing && counts.events.total === 0) ||
    (initialScheduledOffers?.total === 0 &&
      initialDraftOffers?.total === 0 &&
      initialPendingOffers?.total === 0)
  ) {
    return (
      <EmptyIndividualOffersContainer
        imgSrc={pendingImage}
        offerStatus={OfferStatus.DRAFT}
      />
    )
  }

  return (
    <>
      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.SCHEDULED}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.SCHEDULED}
        label="Offres programmées"
        searchButtonId={searchButtonId}
        sortType={sortType}
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.SCHEDULED,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
              orderByDesc: sortType === 'sort_desc',
            },
          })
        }}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.DRAFT}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.DRAFT}
        label="Offres brouillons"
        searchButtonId={searchButtonId}
        sortType={sortType}
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.DRAFT,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
              orderByDesc: sortType === 'sort_desc',
            },
          })
        }}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.PENDING}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.PENDING}
        label="Offres en instruction"
        searchButtonId={searchButtonId}
        sortType={sortType}
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.PENDING,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
              orderByDesc: sortType === 'sort_desc',
            },
          })
        }}
      />
    </>
  )
}
