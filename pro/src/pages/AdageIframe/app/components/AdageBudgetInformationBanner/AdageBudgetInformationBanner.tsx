import { isBudgetFreezeNoticeActive } from '@/commons/core/OfferEducational/utils/isBudgetFreezeNoticeActive'
import { Banner, BannerVariants } from '@/design-system/Banner/Banner'

import styles from './AdageBudgetInformationBanner.module.scss'

export const AdageBudgetInformationBanner = () => {
  if (!isBudgetFreezeNoticeActive()) {
    return null
  }

  return (
    <div className={styles['banner-container']}>
      <Banner
        title="Informations sur les crédits 2027"
        description="Les crédits pass Culture de votre établissement pour la 2e période de l’année scolaire 2026-2027 ne sont pas encore disponibles. Vous ne pouvez donc pas réserver d’actions payantes. Les réservations d’actions gratuites, les pré-réservations et les prises de contact avec des partenaires culturels sont toujours possibles."
        variant={BannerVariants.WARNING}
      />
    </div>
  )
}
