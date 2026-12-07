import { useAnalytics } from '@/app/App/analytics/firebase'
import { HomepageEvents } from '@/commons/core/FirebaseEvents/constants'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { Card } from '@/ui-kit/Card/Card'

import type { OffersCardVariant } from '../types'
import bookableOffers from './assets/bookable-offers.webp'
import individualOffers from './assets/individual-offers.webp'
import templateOffers from './assets/template-offers.webp'
import styles from './OffersEmptyStateCard.module.scss'

const EMPTY_STATE_CONFIG = {
  BOOKABLE: {
    title: 'Adresser une offre réservable à un établissement scolaire',
    description:
      'L’offre réservable, datée et tarifée, est destinée à un seul établissement scolaire pour que le projet que vous avez co-construit ensemble puisse se réaliser.',
    buttonLabel: 'Créer une offre réservable',
    to: '/offre/creation/collectif',
    imageSrc: bookableOffers,
  },
  TEMPLATE: {
    title:
      'Rendre vos offres visibles à tous les établissements scolaires sur ADAGE',
    description:
      "Les offres vitrines vous permettent de présenter vos propositions aux enseignants afin qu'ils puissent vous contacter pour co-construire des projets d'éducation artistique et culturelle.",
    buttonLabel: 'Créer une offre vitrine',
    to: '/offre/creation/collectif/vitrine',
    imageSrc: templateOffers,
  },
  INDIVIDUAL: {
    title: 'Proposer vos offres sur l’application mobile pass Culture',
    description:
      "Les offres individuelles vous permettent de présenter vos propositions culturelles sur l'application.",
    buttonLabel: 'Créer une offre individuelle',
    to: '/offre/individuelle/creation/description',
    imageSrc: individualOffers,
  },
} satisfies Record<OffersCardVariant, unknown>

export const OffersEmptyStateCard = ({
  isReadOnly,
  variant,
}: {
  isReadOnly: boolean
  variant: OffersCardVariant
}) => {
  const { logEvent } = useAnalytics()
  const cardContent = EMPTY_STATE_CONFIG[variant]

  const logCreateOfferClick = () =>
    logEvent(HomepageEvents.CLICKED_CREATE_OFFER, {
      offersVariant: variant,
      hasOffers: false,
    })

  return (
    <Card>
      <Card.Image
        src={cardContent.imageSrc}
        alt=""
        className={styles['image']}
      />
      <Card.Header title={cardContent.title} />
      <Card.Content>
        <p>{cardContent.description}</p>
      </Card.Content>
      <Card.Footer>
        <Button
          label={cardContent.buttonLabel}
          variant={ButtonVariant.SECONDARY}
          color={ButtonColor.NEUTRAL}
          to={cardContent.to}
          as="router-link"
          onClick={logCreateOfferClick}
          disabled={isReadOnly}
        />
      </Card.Footer>
    </Card>
  )
}
