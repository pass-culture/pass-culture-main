import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { EmptyIndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/components/EmptyIndividualOffersContainer/EmptyIndividualOffersContainer'
import type { FormFilters } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import { searchOffersQueryAndKey } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/utils'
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
  searchFilters: FormFilters
  nameOrEan: string | null
}

export const PendingOffersTables = ({
  nameOrEan,
  isThing,
  counts,
  searchButtonId,
  sortType,
  searchFilters,
}: PublishedIndividualOffersContainerProps): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const apiCall = isThing ? api.listThingOffers : api.listEventOffers
  const { query: scheduledQuery, key: scheduledKey } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue.id,
    isThing,
    sortType,
    status: OfferStatus.SCHEDULED,
    searchFilters,
  })
  const { data: initialScheduledOffers } = useSWR(scheduledKey, () =>
    apiCall(scheduledQuery)
  )

  const { query: draftQuery, key: draftKey } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue.id,
    isThing,
    sortType,
    status: OfferStatus.DRAFT,
    searchFilters,
  })
  const { data: initialDraftOffers } = useSWR(draftKey, () =>
    apiCall(draftQuery)
  )

  const { query: pendingQuery, key: pendingKey } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue.id,
    isThing,
    sortType,
    status: OfferStatus.PENDING,
    searchFilters,
  })
  const { data: initialPendingOffers } = useSWR(pendingKey, () =>
    apiCall(pendingQuery)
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
        searchFilters={searchFilters}
        nameOrEan={nameOrEan}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.DRAFT}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.DRAFT}
        label="Offres brouillons"
        searchButtonId={searchButtonId}
        sortType={sortType}
        searchFilters={searchFilters}
        nameOrEan={nameOrEan}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.PENDING}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.PENDING}
        label="Offres en instruction"
        searchButtonId={searchButtonId}
        sortType={sortType}
        searchFilters={searchFilters}
        nameOrEan={nameOrEan}
      />
    </>
  )
}
