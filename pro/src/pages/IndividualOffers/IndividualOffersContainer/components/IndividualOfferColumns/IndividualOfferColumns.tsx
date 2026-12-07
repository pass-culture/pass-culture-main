import { hasProperty } from 'commons/utils/types'
import { IndividualActionsCells } from 'pages/IndividualOffers/IndividualOffersContainer/components/IndividualOfferColumns/components/IndividualActionsCells/IndividualActionsCells'

import {
  type EventOfferResponseModel,
  OfferStatus,
  type ThingOfferResponseModel,
} from '@/apiClient/v1'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { computeAddressDisplayName } from '@/commons/format/venuesService'
import type { Column } from '@/ui-kit/Table/Table'

import { OfferNameCell } from './components/OfferNameCell/OfferNameCell'

interface GetIndividualOfferColumnsProps {
  isThing: boolean
  offerStatus: OfferStatus
  isReadOnly?: boolean
}
export function getIndividualOfferColumns({
  isThing,
  offerStatus,
  isReadOnly = false,
}: GetIndividualOfferColumnsProps): Column<
  ThingOfferResponseModel | EventOfferResponseModel
>[] {
  const columns: Column<ThingOfferResponseModel | EventOfferResponseModel>[] = [
    {
      id: 'name',
      label: 'Nom de l’offre',
      render: (offer: ThingOfferResponseModel | EventOfferResponseModel) => {
        const offerLink = getIndividualOfferUrl({
          offerId: offer.id,
          mode:
            offerStatus === OfferStatus.DRAFT
              ? OFFER_WIZARD_MODE.CREATION
              : OFFER_WIZARD_MODE.EDITION,
          step:
            offerStatus === OfferStatus.DRAFT
              ? INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION
              : INDIVIDUAL_OFFER_WIZARD_STEP_IDS.EXPOSURE,
        })

        return <OfferNameCell offer={offer} offerLink={offerLink} />
      },
    },
    !isThing
      ? {
          id: 'address',
          label: 'Localisation',
          render: (offer: EventOfferResponseModel | ThingOfferResponseModel) =>
            hasProperty(offer, 'location') && offer.location
              ? computeAddressDisplayName(offer.location)
              : '-',
        }
      : null,
    {
      id: 'stocks',
      label: 'Stocks',
      render: (offer: ThingOfferResponseModel | EventOfferResponseModel) => {
        let totalRemainingStock = 0

        if (offer.remainingQuantity === 'unlimited') {
          return 'Illimité'
        }
        totalRemainingStock += Number(offer.remainingQuantity)
        return new Intl.NumberFormat('fr-FR').format(totalRemainingStock)
      },
    },
    {
      id: 'bookingsCount',
      label: 'Réservations',
      render: (offer: ThingOfferResponseModel | EventOfferResponseModel) => (
        <div>{offer.bookingsCount || '-'}</div>
      ),
    },
  ].filter((col) => col !== null)

  if (!isReadOnly) {
    columns.push({
      id: 'actions',
      label: 'Actions',
      centerHeader: true,
      render: (offer) => {
        const offerLink = getIndividualOfferUrl({
          offerId: offer.id,
          mode:
            offerStatus === OfferStatus.DRAFT
              ? OFFER_WIZARD_MODE.CREATION
              : OFFER_WIZARD_MODE.EDITION,
          step:
            offerStatus === OfferStatus.DRAFT
              ? INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION
              : INDIVIDUAL_OFFER_WIZARD_STEP_IDS.EXPOSURE,
        })
        const editionStockLink = getIndividualOfferUrl({
          offerId: offer.id,
          mode: OFFER_WIZARD_MODE.EDITION,
          step: !isThing
            ? INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TIMETABLE
            : INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TARIFS,
        })

        return (
          <IndividualActionsCells
            offer={offer}
            isThing={isThing}
            offerStatus={offerStatus}
            isHeadline={offer.isHeadlineOffer}
            editionOfferLink={offerLink}
            editionStockLink={editionStockLink}
          />
        )
      },
    })
  }

  return columns
}
