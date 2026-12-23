import cn from 'classnames'
import type React from 'react'
import { useLocation } from 'react-router'

import type {
  GetCollectiveOfferResponseModel,
  GetCollectiveOfferTemplateResponseModel,
} from '@/apiClient/v1'
import { ContentLayout } from '@/app/App/layouts/ContentLayout/ContentLayout'
import { FullLayout } from '@/app/App/layouts/FullLayout/FullLayout'
import { isCollectiveOfferTemplate } from '@/commons/core/OfferEducational/types'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { ensureSelectedPartnerVenue } from '@/commons/store/user/selectors'
import { withVenueHelpers } from '@/commons/utils/withVenueHelpers'
import { Tag } from '@/design-system/Tag/Tag'
import {
  getCollectiveOfferActiveStep,
  getCollectiveOfferTemplateActiveStep,
} from '@/pages/CollectiveOffer/CollectiveOfferLayout/utils/getActiveStep'
import { getPanelId, getTabId } from '@/ui-kit/Tabs/Tabs'

import styles from './CollectiveOfferLayout.module.scss'
import { CollectiveOfferCreationNavigation } from './CollectiveOfferNavigation/CollectiveOfferCreationNavigation'
import { CollectiveOfferEditionNavigation } from './CollectiveOfferNavigation/CollectiveOfferEditionNavigation'
import { CollectiveOfferTemplateCreationNavigation } from './CollectiveOfferTemplateNavigation/CollectiveOfferTemplateCreationNavigation'
import { CollectiveOfferTemplateEditionNavigation } from './CollectiveOfferTemplateNavigation/CollectiveOfferTemplateEditionNavigation'

type CollectiveOfferNavigationProps = {
  pathname: string
  isCreation: boolean
  offer?: GetCollectiveOfferResponseModel
  requestId: string | null
}

function _renderCollectiveOfferNavigation({
  offer,
  isCreation,
  requestId,
  pathname,
}: CollectiveOfferNavigationProps) {
  const activeStep = getCollectiveOfferActiveStep(pathname)
  if (isCreation) {
    return (
      <CollectiveOfferCreationNavigation
        activeStep={activeStep}
        requestId={requestId}
        offer={offer}
      />
    )
  }
  return (
    <CollectiveOfferEditionNavigation
      activeStep={activeStep}
      offerId={offer?.id}
    />
  )
}

type CollectiveOfferTemplateNavigationProps = {
  pathname: string
  isCreation: boolean
  offer?: GetCollectiveOfferTemplateResponseModel
  backBtnId?: string
}

function _renderCollectiveOfferTemplateNavigation({
  offer,
  isCreation,
  pathname,
  backBtnId,
}: CollectiveOfferTemplateNavigationProps) {
  const activeStep = getCollectiveOfferTemplateActiveStep(pathname)
  if (isCreation) {
    return (
      <CollectiveOfferTemplateCreationNavigation
        activeStep={activeStep}
        offer={offer}
      />
    )
  }
  return (
    <CollectiveOfferTemplateEditionNavigation
      offer={offer}
      backBtnId={backBtnId}
    />
  )
}

export interface CollectiveOfferLayoutProps {
  children: React.ReactNode | React.ReactNode[]
  subTitle?: string
  headerActions?: React.ReactNode
  isCreation?: boolean
  isTemplate?: boolean
  /** In creation, whether the step is a form displayed in a narrow container below the stepper. */
  isNarrow?: boolean
  requestId?: string | null
  offer?:
    | GetCollectiveOfferResponseModel
    | GetCollectiveOfferTemplateResponseModel
  backBtnId?: string
}

export const CollectiveOfferLayout = ({
  children,
  subTitle,
  headerActions,
  isCreation = false,
  isTemplate = false,
  isNarrow = false,
  requestId = null,
  offer,
  backBtnId,
}: CollectiveOfferLayoutProps): JSX.Element => {
  const location = useLocation()
  const pathname = location.pathname
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const isClosed = withVenueHelpers(selectedPartnerVenue).isClosed

  const isSummaryPage = pathname.includes('recapitulatif')
  const getTitle = () => {
    if (isCreation && isTemplate) return 'Créer une offre vitrine'
    if (isCreation) return 'Créer une offre réservable'
    if (isSummaryPage) return 'Récapitulatif'
    return "Modifier l'offre"
  }

  const isTemplateOffer =
    (!offer && isTemplate) || isCollectiveOfferTemplate(offer)

  // Get the active step for ARIA attributes
  const activeStep = isTemplateOffer
    ? getCollectiveOfferTemplateActiveStep(pathname)
    : getCollectiveOfferActiveStep(pathname)

  const shouldDisplayNavigation =
    !isClosed && selectedPartnerVenue.allowedOnAdage
  // Only bookable offers in edition mode display Tabs
  const hasTabs = shouldDisplayNavigation && !isCreation && !isTemplateOffer
  const contentDivProps: Record<string, string> = hasTabs
    ? {
        id: getPanelId(activeStep),
        role: 'tabpanel',
        'aria-labelledby': getTabId(activeStep),
      }
    : {}

  const content = (
    <div
      className={cn(styles['content'], {
        [styles['content-creation']]: isCreation,
      })}
    >
      <div className={styles['header-container']}>
        <div className={styles['headings-wrapper']}>
          {isTemplate && <Tag label="Offre vitrine" />}
          <h1 className={styles['title']}>{getTitle()}</h1>
          {subTitle && <p className={styles['subtitle']}>{subTitle}</p>}
        </div>
        {headerActions && (
          <div className={styles['header-actions']}>{headerActions}</div>
        )}
      </div>
      {!isClosed && (
        <>
          {/* TODO (igabriele, 2026-04-27): Isn't that the role of routing permissions to guarantee this prop is true? */}
          {selectedPartnerVenue.allowedOnAdage &&
            (isTemplateOffer
              ? _renderCollectiveOfferTemplateNavigation({
                  isCreation,
                  pathname,
                  offer,
                  backBtnId,
                })
              : _renderCollectiveOfferNavigation({
                  isCreation,
                  pathname,
                  offer,
                  requestId,
                }))}
        </>
      )}
      <div
        className={cn({
          [styles['content-narrow']]: isCreation && isNarrow,
        })}
        {...contentDivProps}
      >
        {children}
      </div>
    </div>
  )

  return isCreation ? (
    <FullLayout
      showConnectedAs
      headerPropsOverride={{ showBackToPartnerSpaceButton: true }}
    >
      {content}
    </FullLayout>
  ) : (
    <ContentLayout>{content}</ContentLayout>
  )
}
