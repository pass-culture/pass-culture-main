import cn from 'classnames'
import type { ReactNode } from 'react'
import { useNavigate } from 'react-router'

import { api } from '@/apiClient/api'
import {
  type GetIndividualOfferResponseModelV2,
  OfferStatus,
} from '@/apiClient/v1'
import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { useActiveStep } from '@/commons/hooks/useActiveStep'
import { useOfferWizardMode } from '@/commons/hooks/useOfferWizardMode'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { Banner, BannerVariants } from '@/design-system/Banner/Banner'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonSize,
  ButtonVariant,
} from '@/design-system/Button/types'
import fullTrashIcon from '@/icons/full-trash.svg'
import { IndividualOfferTitle } from '@/pages/IndividualOfferWizard/IndividualOfferTitle/IndividualOfferTitle'
import { getPanelId, getTabId } from '@/ui-kit/Tabs/Tabs'

import { IndividualOfferNavigation } from './components/IndividualOfferNavigation/IndividualOfferNavigation'
import { OfferPublicationEdition } from './components/OfferPublicationEdition/OfferPublicationEdition'
import { OfferStatusBanner } from './components/OfferStatusBanner/OfferStatusBanner'
import { Status } from './components/Status/Status'
import styles from './IndividualOfferLayout.module.scss'

// These creation steps use the whole width of the page, the others are narrow forms.
const WIDE_CREATION_STEPS: string[] = [
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS.TIMETABLE,
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS.SUMMARY,
]

export interface IndividualOfferLayoutProps {
  children: ReactNode
  offer: GetIndividualOfferResponseModelV2 | null
}

// TODO (igabriele, 2025-08-18): Get `offer` directly from context (DRY, complexity).
export const IndividualOfferLayout = ({
  children,
  offer,
}: IndividualOfferLayoutProps) => {
  const { hasPublishedOfferWithSameEan } = useIndividualOfferContext()
  const mode = useOfferWizardMode()
  // Must match the active step computed in IndividualOfferNavigation so the
  // tabpanel id matches the selected tab's aria-controls.
  const activeStep = useActiveStep(
    Object.values(INDIVIDUAL_OFFER_WIZARD_STEP_IDS)
  )

  // All offer's publication dates can be manually edited except for:
  // - rejected offers
  // - offers synchronized with a provider
  const canEditPublicationDates =
    !!offer && offer.status !== OfferStatus.REJECTED && !offer.lastProvider

  const displayUpdatePublicationAndBookingDates =
    offer &&
    canEditPublicationDates &&
    [
      OfferStatus.ACTIVE,
      OfferStatus.INACTIVE,
      OfferStatus.PUBLISHED,
      OfferStatus.SCHEDULED,
    ].includes(offer.status)

  const snackBar = useSnackBar()
  const navigate = useNavigate()

  const shouldDisplayOfferName = mode === OFFER_WIZARD_MODE.CREATION

  const onDeleteOfferWithAlreadyExistingEan = async () => {
    if (!offer) {
      return
    }
    try {
      await api.deleteDraftOffers({ body: { ids: [offer.id] } })
    } catch {
      snackBar.error(
        'Une erreur s’est produite lors de la suppression de l’offre'
      )
      return
    }
    snackBar.success('Votre brouillon a bien été supprimé')
    await navigate('/offres')
  }

  const isNarrow =
    mode === OFFER_WIZARD_MODE.CREATION &&
    !WIDE_CREATION_STEPS.includes(activeStep)

  // Only add ARIA attributes in EDITION mode (when Tabs are displayed)
  const contentDivProps: Record<string, string> =
    mode === OFFER_WIZARD_MODE.EDITION
      ? {
          id: getPanelId(activeStep),
          role: 'tabpanel',
          ['aria-labelledby']: getTabId(activeStep),
        }
      : {}

  return (
    <>
      <div className={styles['header-container']}>
        <h1 className={styles.title}>
          <IndividualOfferTitle offer={offer} mode={mode} />
        </h1>

        <div className={styles['status-container']}>
          {offer &&
            mode !== OFFER_WIZARD_MODE.CREATION &&
            (displayUpdatePublicationAndBookingDates ? (
              <OfferPublicationEdition offer={offer} />
            ) : (
              <span className={styles.status}>
                {
                  <Status
                    offer={offer}
                    canEditPublicationDates={canEditPublicationDates}
                  />
                }
              </span>
            ))}
        </div>
      </div>
      {offer && shouldDisplayOfferName && (
        <p className={styles['offer-title']}>{offer.name}</p>
      )}
      {offer && <OfferStatusBanner status={offer.status} />}
      {hasPublishedOfferWithSameEan && (
        <div className={styles['ean-already-exists-callout']}>
          <Banner
            variant={BannerVariants.ERROR}
            title="Votre brouillon d’offre est obsolète car vous avez déjà publié une offre avec cet EAN"
            description={
              <>
                <p className={styles['ean-already-exists-callout-description']}>
                  Vous ne pouvez pas publier 2 offres avec un EAN similaire.
                </p>
                <Button
                  onClick={() => void onDeleteOfferWithAlreadyExistingEan()}
                  variant={ButtonVariant.TERTIARY}
                  color={ButtonColor.NEUTRAL}
                  size={ButtonSize.SMALL}
                  icon={fullTrashIcon}
                  label="Supprimer ce brouillon"
                />
              </>
            }
          />
        </div>
      )}
      <IndividualOfferNavigation />

      <div
        className={cn(styles.content, {
          [styles['content-narrow']]: isNarrow,
        })}
        {...contentDivProps}
      >
        {children}
      </div>
    </>
  )
}
