import { OfferStatus } from 'apiClient/v1'
import styles from './EmptyIndividualOffersContainer.module.scss'

type EmptyIndividualOffersContainerProps = {
  imgSrc: string
  offerStatus: OfferStatus
}

export const EmptyIndividualOffersContainer = ({
  imgSrc,
  offerStatus,
}: Readonly<EmptyIndividualOffersContainerProps>): JSX.Element => {
  let offerStatusStr = ''
  switch (offerStatus) {
    case OfferStatus.PUBLISHED:
    case OfferStatus.SOLD_OUT:
    case OfferStatus.ACTIVE:
      offerStatusStr = 'publiée'
      break
    case OfferStatus.SCHEDULED:
    case OfferStatus.PENDING:
    case OfferStatus.DRAFT:
      offerStatusStr = 'en attente'
      break

    case OfferStatus.EXPIRED:
    case OfferStatus.REJECTED:
    case OfferStatus.INACTIVE:
      offerStatusStr = 'archivée'
      break
  }
  return (
    <div className={styles['empty-individual-offers-container']}>
      <img alt="" aria-hidden src={imgSrc} />
      <p className={styles['empty-individual-offers-text']}>
        Aucune offre {offerStatusStr} pour l'instant
      </p>
    </div>
  )
}
