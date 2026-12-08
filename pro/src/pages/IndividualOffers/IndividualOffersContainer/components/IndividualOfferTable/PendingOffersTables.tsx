import { GET_THING_OFFER_QUERY_KEY } from 'commons/config/swrQueryKeys'
import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { EmptyIndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/components/EmptyIndividualOffersContainer/EmptyIndividualOffersContainer'
import useSWR from 'swr'

import { api } from 'apiClient/api'
import { OfferStatus, type OffersCountsResponseModel } from 'apiClient/v1'
import pendingImage from '../../assets/CalendarEmptyBox.svg'
import { IndividualOfferTable } from './IndividualOfferTable'

type PublishedIndividualOffersContainerProps = {
  isThing: boolean
  counts: OffersCountsResponseModel
}

export const PendingOffersTables = ({
  isThing,
  counts,
}: PublishedIndividualOffersContainerProps): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const apiCall = isThing ? api.listThingOffers : api.listEventOffers
  const { data: initialScheduledOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, OfferStatus.SCHEDULED, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.SCHEDULED,
          limit: 3,
        },
      })
  )
  const { data: initialDraftOffers } = useSWR(
    [GET_THING_OFFER_QUERY_KEY, isThing, OfferStatus.DRAFT, null],
    () =>
      apiCall({
        query: {
          venueId: selectedPartnerVenue.id,
          status: OfferStatus.DRAFT,
          limit: 3,
        },
      })
  )

  if (
    (isThing && counts.things.total === 0) ||
    (!isThing && counts.events.total === 0) ||
    (initialScheduledOffers?.total === 0 && initialDraftOffers?.total === 0)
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
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.SCHEDULED,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
            },
          })
        }}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.DRAFT}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.DRAFT}
        label="Offres brouillons"
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.DRAFT,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
            },
          })
        }}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.PENDING}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.PENDING}
        label="Offres en instruction"
        doApiCall={(nextCursor: string | null) => {
          return apiCall({
            query: {
              venueId: selectedPartnerVenue.id,
              status: OfferStatus.PENDING,
              cursor: nextCursor,
              limit: nextCursor ? 10 : 3,
            },
          })
        }}
      />
    </>
  )
}
