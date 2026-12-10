import { GET_THING_OFFER_QUERY_KEY } from 'commons/config/swrQueryKeys'
import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { EmptyIndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/components/EmptyIndividualOffersContainer/EmptyIndividualOffersContainer'
import type { SortTypes } from 'pages/IndividualOffers/IndividualOffersContainer/IndividualOffersContainer'
import useSWR from 'swr'

import { api } from 'apiClient/api'
import { OfferStatus, type OffersCountsResponseModel } from 'apiClient/v1'
import publishedImage from '../../assets/EmptyTablet.png'
import { IndividualOfferTable } from './IndividualOfferTable'

type PublishedIndividualOffersContainerProps = {
  isThing: boolean
  counts: OffersCountsResponseModel
  searchButtonId: string
  sortType: SortTypes
}

export const PublishedOffersTables = ({
  isThing,
  counts,
  searchButtonId,
  sortType,
}: PublishedIndividualOffersContainerProps): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const apiCall = isThing ? api.listThingOffers : api.listEventOffers
  const { data: initialSoldoutdOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, sortType, OfferStatus.SOLD_OUT, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.SOLD_OUT,
          limit: 3,
          orderByDesc: sortType === 'sort_desc',
        },
      })
  )
  const { data: initialActiveOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, sortType, OfferStatus.ACTIVE, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.ACTIVE,
          limit: 3,
          orderByDesc: sortType === 'sort_desc',
        },
      })
  )

  if (
    (isThing && counts.things.total === 0) ||
    (!isThing && counts.events.total === 0) ||
    (initialSoldoutdOffers?.total === 0 && initialActiveOffers?.total === 0)
  ) {
    return (
      <EmptyIndividualOffersContainer
        imgSrc={publishedImage}
        offerStatus={OfferStatus.PUBLISHED}
      />
    )
  }

  return (
    <>
      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.SOLD_OUT}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.SOLD_OUT}
        sortType={sortType}
        label="Offres épuisées"
        searchButtonId={searchButtonId}
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.SOLD_OUT,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
              orderByDesc: sortType === 'sort_desc',
            },
          })
        }}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.ACTIVE}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.ACTIVE}
        label="Offres actives"
        searchButtonId={searchButtonId}
        sortType={sortType}
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.ACTIVE,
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
