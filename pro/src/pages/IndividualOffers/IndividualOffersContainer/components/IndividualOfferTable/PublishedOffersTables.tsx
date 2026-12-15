import { useAppSelector } from 'commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from 'commons/store/user/selectors'
import { EmptyIndividualOffersContainer } from 'pages/IndividualOffers/IndividualOffersContainer/components/EmptyIndividualOffersContainer/EmptyIndividualOffersContainer'
import type { FormFilters } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOffersFilters/IndividualOffersFilters'
import { searchOffersQueryAndKey } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferTable/utils'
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
  searchFilters: FormFilters
  sortType: SortTypes
  nameOrEan: string | null
}

export const PublishedOffersTables = ({
  nameOrEan,
  isThing,
  counts,
  searchButtonId,
  searchFilters,
  sortType,
}: PublishedIndividualOffersContainerProps): JSX.Element => {
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const apiCall = isThing ? api.listThingOffers : api.listEventOffers

  const { query: soldOutQuery, key: soldOutKey } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue.id,
    isThing,
    sortType,
    status: OfferStatus.SOLD_OUT,
    searchFilters,
  })
  const { data: initialSoldoutdOffers } = useSWR(soldOutKey, () =>
    apiCall(soldOutQuery)
  )

  const { query: activeQuery, key: activeKey } = searchOffersQueryAndKey({
    nameOrEan,
    venueId: selectedPartnerVenue.id,
    isThing,
    sortType,
    status: OfferStatus.ACTIVE,
    searchFilters,
  })
  const { data: initialActiveOffers } = useSWR(activeKey, () =>
    apiCall(activeQuery)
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
        searchFilters={searchFilters}
        nameOrEan={nameOrEan}
      />

      <IndividualOfferTable
        key={`${selectedPartnerVenue.id}-${OfferStatus.ACTIVE}-${isThing}`}
        isThing={isThing}
        offerStatus={OfferStatus.ACTIVE}
        label="Offres actives"
        searchButtonId={searchButtonId}
        sortType={sortType}
        searchFilters={searchFilters}
        nameOrEan={nameOrEan}
      />
    </>
  )
}
