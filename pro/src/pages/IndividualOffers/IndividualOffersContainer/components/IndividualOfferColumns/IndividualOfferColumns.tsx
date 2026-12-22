import { FORMAT_DD_MM_YYYY } from 'commons/utils/date'
import { hasProperty } from 'commons/utils/types'
import { format } from 'date-fns'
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
import styles from './IndividualOfferColumns.module.scss'

interface GetIndividualOfferColumnsProps {
  isThing: boolean
  offerStatus: OfferStatus
  isReadOnly?: boolean
  searchButtonId?: string
  isNFDEnabled?: boolean
  onOfferRemoved?: (offerId: number) => void | Promise<void>
  onOfferImageUploaded?: (offerId: number, url: string) => void | Promise<void>
}
export function getIndividualOfferColumns({
  isThing,
  offerStatus,
  isReadOnly = false,
  searchButtonId,
  isNFDEnabled,
  onOfferRemoved,
  onOfferImageUploaded,
}: GetIndividualOfferColumnsProps): Column<
  ThingOfferResponseModel | EventOfferResponseModel
>[] {
  const getOfferLink = (
    offer: ThingOfferResponseModel | EventOfferResponseModel
  ) => {
    const isNfdOffer = offer.nature && offer.format && isNFDEnabled
    const descriptionStep = isNfdOffer
      ? INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION_V2
      : INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION

    return getIndividualOfferUrl({
      offerId: offer.id,
      mode:
        offerStatus === OfferStatus.DRAFT
          ? OFFER_WIZARD_MODE.CREATION
          : OFFER_WIZARD_MODE.EDITION,
      step:
        offerStatus === OfferStatus.DRAFT
          ? descriptionStep
          : INDIVIDUAL_OFFER_WIZARD_STEP_IDS.EXPOSURE,
    })
  }

  const getEditOfferLink = (
    offer: ThingOfferResponseModel | EventOfferResponseModel
  ) =>
    offerStatus === OfferStatus.DRAFT
      ? getOfferLink(offer)
      : getIndividualOfferUrl({
          offerId: offer.id,
          mode: OFFER_WIZARD_MODE.EDITION,
          step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION,
        })

  const columns: Column<ThingOfferResponseModel | EventOfferResponseModel>[] = [
    {
      id: 'name',
      label: 'Nom de l’offre',
      render: (offer: ThingOfferResponseModel | EventOfferResponseModel) => (
        <OfferNameCell offer={offer} offerLink={getOfferLink(offer)} />
      ),
    },
    !isThing
      ? {
          id: 'address',
          label: 'Adresse',
          render: (
            offer: EventOfferResponseModel | ThingOfferResponseModel
          ) => {
            const address =
              hasProperty(offer, 'location') && offer.location
                ? computeAddressDisplayName(offer.location)
                : '-'

            return (
              <p className={styles['cropped-cell']} title={address}>
                {address}
              </p>
            )
          },
        }
      : null,
    !isThing
      ? {
          id: 'dates',
          label: 'Dates',
          render: (
            offer: EventOfferResponseModel | ThingOfferResponseModel
          ) => {
            if (
              hasProperty(offer, 'firstBeginningDate') &&
              offer.firstBeginningDate
            ) {
              const fromDate = new Date(offer.firstBeginningDate)
              if (
                hasProperty(offer, 'lastBeginningDate') &&
                offer.lastBeginningDate
              ) {
                const toDate = offer.lastBeginningDate
                return `Du ${format(fromDate, FORMAT_DD_MM_YYYY)} au ${format(
                  toDate,
                  FORMAT_DD_MM_YYYY
                )}`
              } else {
                return format(fromDate, FORMAT_DD_MM_YYYY)
              }
            } else {
              return '-'
            }
          },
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
    offerStatus !== OfferStatus.INACTIVE &&
    offerStatus !== OfferStatus.DRAFT &&
    offerStatus !== OfferStatus.SCHEDULED &&
    offerStatus !== OfferStatus.PENDING
      ? {
          id: 'bookingsCount',
          label: 'Réservations',
          render: (
            offer: ThingOfferResponseModel | EventOfferResponseModel
          ) => <div>{offer.bookingsCount || '-'}</div>,
        }
      : null,
  ].filter((col) => col !== null)

  if (!isReadOnly) {
    columns.push({
      id: 'actions',
      label: 'Actions',
      centerHeader: true,
      render: (offer) => {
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
            editionOfferLink={getEditOfferLink(offer)}
            viewOfferLink={getOfferLink(offer)}
            editionStockLink={editionStockLink}
            searchBtnId={searchButtonId}
            onOfferRemoved={onOfferRemoved}
            onOfferImageUploaded={onOfferImageUploaded}
          />
        )
      },
    })
  }

  return columns
}
