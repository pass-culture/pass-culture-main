import { Link } from 'react-router'

import type {
  EventOfferResponseModel,
  ThingOfferResponseModel,
} from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import {
  Events,
  INDIVIDUAL_OFFERS_NAVIGATION_SOURCE,
} from '@/commons/core/FirebaseEvents/constants'
import { Thumb } from '@/ui-kit/Thumb/Thumb'

import styles from './OfferNameCell.module.scss'

export interface OfferNameCellProps {
  offer: ThingOfferResponseModel | EventOfferResponseModel
  offerLink: string
}

export const OfferNameCell = ({ offer, offerLink }: OfferNameCellProps) => {
  const { logEvent } = useAnalytics()

  const logOfferNavigation = (source: INDIVIDUAL_OFFERS_NAVIGATION_SOURCE) => {
    logEvent(Events.CLICKED_OFFER_FORM_NAVIGATION, {
      used: source,
      offerId: offer.id,
    })
  }

  const onOfferClick = () => {
    logOfferNavigation(INDIVIDUAL_OFFERS_NAVIGATION_SOURCE.TITLE_LINK)
  }

  return (
    <div className={styles['title-column']}>
      <Link
        className={styles['title-column-with-thumb']}
        to={offerLink}
        onClick={onOfferClick}
      >
        <div className={styles['title-column-thumb']}>
          <Thumb url={offer.thumbUrl} size="small" />
        </div>
        <div className={styles['title-column-text']}>
          <p className={styles['title-column-name']} title={offer.name}>
            {offer.name}
          </p>
        </div>
      </Link>
    </div>
  )
}
