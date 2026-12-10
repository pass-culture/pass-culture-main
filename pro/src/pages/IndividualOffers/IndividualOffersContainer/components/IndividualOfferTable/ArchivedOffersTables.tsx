import { GET_THING_OFFER_QUERY_KEY } from 'commons/config/swrQueryKeys'
import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { EmptyIndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/components/EmptyIndividualOffersContainer/EmptyIndividualOffersContainer'
import type { SortTypes } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'
import useSWR from 'swr'

import { api } from 'apiClient/api'
import { OfferStatus, type OffersCountsResponseModel } from 'apiClient/v1'
import archivedImage from '../../assets/EmptyDigitalWindow.png'
import { IndividualOfferTable } from './IndividualOfferTable'

type PublishedIndividualOffersContainerProps = {
  isThing: boolean
  counts: OffersCountsResponseModel
  searchButtonId: string
  sortType: SortTypes
}

export const ArchivedOffersTables = ({
  isThing,
  counts,
  searchButtonId,
  sortType,
}: PublishedIndividualOffersContainerProps): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const apiCall = isThing ? api.listThingOffers : api.listEventOffers
  const { data: initialExpliredOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, sortType, OfferStatus.EXPIRED, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.EXPIRED,
          limit: 3,
          orderByDesc: sortType === 'sort_desc',
        },
      })
  )
  const { data: initialInactiveOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, sortType, OfferStatus.INACTIVE, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.INACTIVE,
          limit: 3,
          orderByDesc: sortType === 'sort_desc',
        },
      })
  )
  const { data: initialRejectedtOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, sortType, OfferStatus.REJECTED, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.REJECTED,
          limit: 3,
          orderByDesc: sortType === 'sort_desc',
        },
      })
  )

  if (
    (isThing && counts.things.total === 0) ||
    (!isThing && counts.events.total === 0) ||
    (initialExpliredOffers?.total === 0 &&
      initialInactiveOffers?.total === 0 &&
      initialRejectedtOffers?.total === 0)
  ) {
    return (
      <EmptyIndividualOffersContainer
        imgSrc={archivedImage}
        offerStatus={OfferStatus.INACTIVE}
      />
    )
  }

  return (
    <>
      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.EXPIRED}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.EXPIRED}
        label="Offres expirées"
        searchButtonId={searchButtonId}
        sortType={sortType}
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.EXPIRED,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
              orderByDesc: sortType === 'sort_desc',
            },
          })
        }}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.INACTIVE}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.INACTIVE}
        label="Offres désactivées"
        searchButtonId={searchButtonId}
        sortType={sortType}
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.INACTIVE,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
              orderByDesc: sortType === 'sort_desc',
            },
          })
        }}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.REJECTED}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.REJECTED}
        label="Offres non conformes"
        searchButtonId={searchButtonId}
        sortType={sortType}
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.REJECTED,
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
