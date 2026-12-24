/* istanbul ignore file */

import cn from 'classnames'
import { useEffect } from 'react'
import { Outlet, useLocation, useMatch, useParams } from 'react-router'

import { ContentLayout } from '@/app/App/layouts/ContentLayout/ContentLayout'
import { FullLayout } from '@/app/App/layouts/FullLayout/FullLayout'
import {
  IndividualOfferContextProvider,
  useIndividualOfferContext,
} from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import { OFFER_WIZARD_MODE } from '@/commons/core/Offers/constants'
import { useAppDispatch } from '@/commons/hooks/useAppDispatch'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useNatureFormatLabels } from '@/commons/hooks/useNatureFormatLabels'
import { useOfferWizardMode } from '@/commons/hooks/useOfferWizardMode'
import { resetNFD } from '@/commons/store/nfd/reducer'
import { scrollToTop } from '@/commons/utils/scrollToTop'
import { IndividualOfferLayout } from '@/components/IndividualOfferLayout/IndividualOfferLayout'
import { Stepper } from '@/design-system/Stepper/Stepper'
import { Tag } from '@/design-system/Tag/Tag'
import { SummaryContent } from '@/ui-kit/SummaryLayout/SummaryContent'
import { SummaryLayout } from '@/ui-kit/SummaryLayout/SummaryLayout'

import styles from './IndividualOfferV2.module.scss'

const NatureFormatTag = () => {
  const { offer } = useIndividualOfferContext()
  const nfd = useAppSelector((state) => state.nfd)
  const { nature, format } = offer ?? nfd
  const { natureLabel, formatLabel } = useNatureFormatLabels(nature, format)

  if (!natureLabel || !formatLabel) {
    return null
  }

  return <Tag label={`${natureLabel} / ${formatLabel}`} />
}

const IndividualOfferV2Edition = () => {
  const { offer } = useIndividualOfferContext()
  const { pathname } = useLocation()

  useEffect(scrollToTop, [pathname])

  return (
    <ContentLayout>
      <IndividualOfferLayout offer={offer}>
        <SummaryLayout>
          <SummaryContent className={styles['edition-content']}>
            <Outlet />
          </SummaryContent>
        </SummaryLayout>
      </IndividualOfferLayout>
    </ContentLayout>
  )
}

export const IndividualOfferV2 = () => {
  const { pathname } = useLocation()
  const mode = useOfferWizardMode()
  const { offerId } = useParams<{ offerId: string }>()
  const dispatch = useAppDispatch()
  const offerPathPrefix = offerId
    ? `/offre/individuelle/v2/${offerId}`
    : '/offre/individuelle/v2'

  useEffect(() => {
    return () => {
      dispatch(resetNFD())
    }
  }, [dispatch])
  const isSummary = useMatch(
    '/offre/individuelle/v2/:offerId/creation/recapitulatif'
  )
  const isConfirmation = useMatch(
    '/offre/individuelle/v2/:offerId/creation/confirmation'
  )

  if (mode === OFFER_WIZARD_MODE.EDITION) {
    return (
      <IndividualOfferContextProvider>
        <IndividualOfferV2Edition />
      </IndividualOfferContextProvider>
    )
  }

  return (
    <IndividualOfferContextProvider>
      <FullLayout>
        <div className={styles['content-wrapper']}>
          {!isConfirmation && (
            <>
              <div className={styles['header']}>
                <h1 className={styles['title']}>Créer une offre</h1>
                <NatureFormatTag />
              </div>
              <div className={styles['stepper-wrapper']}>
                <Stepper
                  activeStep={pathname.split('/').pop() ?? ''}
                  steps={[
                    {
                      id: 'nature-format-domaine',
                      label: 'Nature et format',
                      url: `${offerPathPrefix}/creation/nature-format-domaine`,
                    },
                    {
                      id: 'description',
                      label: 'Description',
                      url: `${offerPathPrefix}/creation/description`,
                    },
                    {
                      id: 'tarifs-modalites',
                      label: 'Tarif et modalités',
                      url: `${offerPathPrefix}/creation/tarifs-modalites`,
                    },
                    {
                      id: 'recapitulatif',
                      label: 'Récapitulatif',
                      url: `${offerPathPrefix}/creation/recapitulatif`,
                    },
                    {
                      id: 'publication',
                      label: 'Publication',
                      url: `${offerPathPrefix}/creation/publication`,
                    },
                  ]}
                />
              </div>
            </>
          )}
          <div
            className={cn(styles['content'], {
              [styles['content-wide']]: isSummary,
            })}
          >
            <Outlet />
          </div>
        </div>
      </FullLayout>
    </IndividualOfferContextProvider>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = IndividualOfferV2
