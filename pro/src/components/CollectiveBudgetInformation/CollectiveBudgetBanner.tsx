import { isBudgetFreezeNoticeActive } from '@/commons/core/OfferEducational/utils/isBudgetFreezeNoticeActive'
import { Banner, BannerVariants } from '@/design-system/Banner/Banner'

export const CollectiveBudgetBanner = () => {
  if (!isBudgetFreezeNoticeActive()) {
    return null
  }

  return (
    <Banner
      title="Part collective du pass Culture 2027"
      description="Les collèges et lycées du ministère de l’Éducation nationale ne connaissent pas encore leurs crédits de dépense pass Culture pour la 2e période de l’année scolaire 2026-2027. Ils ne peuvent donc pas réserver d’offres payantes actuellement. Les réservations d’actions gratuites, les pré-réservations et les prises de contact avec ces établissements scolaires sont toujours possibles."
      variant={BannerVariants.WARNING}
    />
  )
}
