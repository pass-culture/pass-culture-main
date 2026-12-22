import { getOfferEnhancementActionsVisibilityForStatus } from 'commons/core/Offers/utils/getOfferEnhancementActionsVisibility'
import { Button } from 'design-system/Button/Button'
import {
  ButtonColor,
  ButtonSize,
  ButtonVariant,
} from 'design-system/Button/types'
import { useCallback, useRef, useState } from 'react'
import { useSWRConfig } from 'swr'

import { api } from '@/apiClient/api'
import {
  type EventOfferResponseModel,
  type GetIndividualOfferResponseModelV2,
  OfferStatus,
  type ShortHighlightResponseModel,
  type ThingOfferResponseModel,
} from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import {
  GET_OFFERS_COUNTS_QUERY_KEY,
  GET_OFFERS_QUERY_KEY,
  GET_THING_OFFER_QUERY_KEY,
  GET_VENUE_HEADLINE_OFFER_QUERY_KEY,
} from '@/commons/config/swrQueryKeys'
import { useHeadlineOfferContext } from '@/commons/context/HeadlineOfferContext/HeadlineOfferContext'
import {
  EngagementEvents,
  Events,
  INDIVIDUAL_OFFERS_NAVIGATION_SOURCE,
  OFFER_FORM_NAVIGATION_MEDIUM,
} from '@/commons/core/FirebaseEvents/constants'
import { useQuerySearchFilters } from '@/commons/core/Offers/hooks/useQuerySearchFilters'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { ensureSelectedPartnerVenue } from '@/commons/store/user/selectors'
import { IndividualOfferDeactivationDialog } from '@/components/IndividualOfferDeactivationDialog/IndividualOfferDeactivationDialog'
import { OfferHighlightModal } from '@/components/IndividualOfferLayout/components/OfferHighlightCard/OfferHighlightModal'
import { useStoredFilterConfig } from '@/components/OffersTableSearch/utils'
import { Dropdown, type DropdownProps } from '@/design-system/Dropdown/Dropdown'
import { SimpleModal } from '@/design-system/SimpleModal/SimpleModal'
import fullCalendarIcon from '@/icons/full-calendar.svg'
import penIcon from '@/icons/full-edit.svg'
import fullHideIcon from '@/icons/full-hide.svg'
import fullShowIcon from '@/icons/full-show.svg'
import fullStarIcon from '@/icons/full-star.svg'
import fullStockIcon from '@/icons/full-stock.svg'
import fullThreeDotsIcon from '@/icons/full-three-dots.svg'
import fullTrashIcon from '@/icons/full-trash.svg'
import fullValidateIcon from '@/icons/full-validate.svg'
import strokeStarIcon from '@/icons/stroke-star.svg'
import { DeleteOfferDialog } from '@/pages/IndividualOffers/common/DeleteOfferDialog'
import { HeadlineOfferImageDialogs } from '@/pages/IndividualOffers/common/HeadlineOfferImageDialogs'
import { SoldOutHeadlineOfferDialog } from '@/pages/IndividualOffers/common/SoldOutHeadlineOfferDialog'
import type { IndividualOffersFilters } from '@/pages/IndividualOffers/common/types'
import { computeDeletionErrorMessage } from '@/pages/IndividualOffers/utils/computeDeletionErrorMessage'
import { computeDeletionSuccessMessage } from '@/pages/IndividualOffers/utils/computeDeletionSuccessMessage'
import { computeIndividualApiFilters } from '@/pages/IndividualOffers/utils/computeIndividualApiFilters'

import styles from './IndividualActionsCells.module.scss'

interface IndividualActionsCellsProps {
  offer: ThingOfferResponseModel | EventOfferResponseModel
  editionOfferLink: string
  viewOfferLink: string
  editionStockLink: string
  isHeadline: boolean
  searchBtnId?: string
  offerStatus: OfferStatus
  isThing: boolean
  onOfferRemoved?: (offerId: number) => void | Promise<void>
  onOfferImageUploaded?: (offerId: number, url: string) => void | Promise<void>
}

export const IndividualActionsCells = ({
  offer,
  editionOfferLink,
  viewOfferLink,
  editionStockLink,
  isHeadline,
  searchBtnId,
  offerStatus,
  isThing,
  onOfferRemoved,
  onOfferImageUploaded,
}: IndividualActionsCellsProps) => {
  const { storedFilters } = useStoredFilterConfig('individual')
  const {
    headlineOffer,
    isLoading: isHeadlineLoading,
    upsertHeadlineOffer,
    removeHeadlineOffer,
  } = useHeadlineOfferContext()
  const isCurrentHeadline = isHeadlineLoading
    ? isHeadline
    : headlineOffer?.id === offer.id
  const urlSearchFilters = useQuerySearchFilters()
  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)
  const finalSearchFilters = {
    ...urlSearchFilters,
    ...(storedFilters as Partial<IndividualOffersFilters>),
    venueId: selectedPartnerVenue.id,
  }
  const dropdownTriggerRef = useRef<HTMLButtonElement>(null)
  const headlineButtonTriggerRef = useRef<HTMLButtonElement>(null)

  const { mutate } = useSWRConfig()
  const [isConfirmDialogDeleteDraftOpen, setIsConfirmDialogDeleteDraftOpen] =
    useState(false)
  const [isDeactivationDialogOpen, setIsDeactivationDialogOpen] =
    useState(false)
  const [isHighlightModalOpen, setIsHighlightModalOpen] = useState(false)
  const [isSoldOutHeadlineDialogOpen, setIsSoldOutHeadlineDialogOpen] =
    useState(false)
  const [highlightRequests, setHighlightRequests] = useState<
    ShortHighlightResponseModel[]
  >([])

  const [
    isConfirmDialogReplaceHeadlineOfferOpen,
    setIsConfirmDialogReplaceHeadlineOfferOpen,
  ] = useState(false)
  const [
    isDialogForHeadlineOfferWithoutImageOpen,
    setIsDialogForHeadlineOfferWithoutImageOpen,
  ] = useState(false)
  const { logEvent } = useAnalytics()
  const snackBar = useSnackBar()

  const closeDeleteDraftDialog = useCallback(() => {
    /* istanbul ignore next */
    setIsConfirmDialogDeleteDraftOpen(false)
  }, [])
  const closeReplaceHeadlineOfferDialog = useCallback(() => {
    /* istanbul ignore next */
    setIsConfirmDialogReplaceHeadlineOfferOpen(false)
  }, [])

  const { shouldDisplayHeadlineAction } =
    getOfferEnhancementActionsVisibilityForStatus(offer, offerStatus, !isThing)
  const isPendingOffer =
    offerStatus === OfferStatus.SCHEDULED || offerStatus === OfferStatus.DRAFT
  const isArchivedOffer = [
    OfferStatus.EXPIRED,
    OfferStatus.INACTIVE,
    OfferStatus.REJECTED,
  ].includes(offerStatus)
  const isViewOnlyStatus =
    offerStatus === OfferStatus.PENDING || offerStatus === OfferStatus.REJECTED

  const apiFilters = computeIndividualApiFilters({
    finalSearchFilters,
    selectedVenueId: selectedPartnerVenue.id,
  })

  const refreshOfferLists = () =>
    Promise.all([
      // Without data, SWR revalidates while keeping the displayed rows, so the
      // action buttons (and the focus on them) are not unmounted during refresh.
      mutate(
        (key: unknown) =>
          Array.isArray(key) && key[0] === GET_THING_OFFER_QUERY_KEY
      ),
      mutate([GET_OFFERS_COUNTS_QUERY_KEY]),
    ])

  const onConfirmDeleteDraftOffer = async () => {
    try {
      await api.deleteDraftOffers({
        body: {
          ids: [offer.id],
        },
      })
    } catch {
      setIsConfirmDialogDeleteDraftOpen(false)
      snackBar.error(computeDeletionErrorMessage(1))
      return
    }

    setIsConfirmDialogDeleteDraftOpen(false)
    await onOfferRemoved?.(offer.id)
    snackBar.success(computeDeletionSuccessMessage(1), searchBtnId)
    logEvent(Events.DELETE_DRAFT_OFFER, {
      used: OFFER_FORM_NAVIGATION_MEDIUM.OFFERS_TRASH_ICON,
      offerId: offer.id,
      offerType: 'individual',
      isDraft: true,
    })
    await Promise.all([
      mutate([GET_OFFERS_QUERY_KEY, apiFilters]),
      refreshOfferLists(),
    ])
  }

  const onConfirmReplaceHeadlineOffer = async () => {
    await upsertHeadlineOffer({
      offerId: offer.id,
      context: { actionType: 'replace' },
    })
    setIsConfirmDialogReplaceHeadlineOfferOpen(false)
  }

  const updateOfferActiveStatus = async (isActive: boolean) => {
    try {
      await api.patchOffersActiveStatus({
        body: { ids: [offer.id], isActive },
      })
    } catch {
      if (!isActive) {
        setIsDeactivationDialogOpen(false)
      }
      snackBar.error(
        isActive
          ? 'Une erreur est survenue lors de l’activation de l’offre'
          : 'Une erreur est survenue lors de la mise en pause de l’offre'
      )
      return
    }

    if (!isActive) {
      setIsDeactivationDialogOpen(false)
    }
    await onOfferRemoved?.(offer.id)
    snackBar.success(
      isActive
        ? 'L’offre a bien été publiée.'
        : 'L’offre a bien été mise en pause.',
      searchBtnId
    )
    await Promise.all([
      refreshOfferLists(),
      mutate([GET_VENUE_HEADLINE_OFFER_QUERY_KEY, selectedPartnerVenue.id]),
    ])
  }

  const onClickLinkHighlight = async () => {
    let currentOffer: GetIndividualOfferResponseModelV2
    try {
      currentOffer = await api.getOffer({ path: { offer_id: offer.id } })
    } catch {
      snackBar.error(
        'Une erreur est survenue lors du chargement des temps forts de l’offre'
      )
      return
    }

    setHighlightRequests(currentOffer.highlightRequests)
    logEvent(EngagementEvents.HAS_REQUESTED_HIGHLIGHTS, {
      offerId: offer.id,
      action: currentOffer.highlightRequests.length > 0 ? 'edited' : 'started',
    })
    setIsHighlightModalOpen(true)
  }

  async function onClickAddHeadlineOffer() {
    if (offerStatus === OfferStatus.SOLD_OUT && !isCurrentHeadline) {
      setIsSoldOutHeadlineDialogOpen(true)
      return
    }
    if (!shouldDisplayHeadlineAction) {
      snackBar.error(
        'Seules les offres au statut « Publié » peuvent être mises à la une.'
      )
      return
    }
    if (isCurrentHeadline) {
      await removeHeadlineOffer({ offerId: offer.id })
    } else if (offer.thumbUrl) {
      if (headlineOffer?.id) {
        setIsConfirmDialogReplaceHeadlineOfferOpen(true)
      } else {
        await upsertHeadlineOffer({
          offerId: offer.id,
          context: { actionType: 'add' },
        })
      }
    } else {
      setIsDialogForHeadlineOfferWithoutImageOpen(true)
    }
  }

  const logOfferNavigation = (source: INDIVIDUAL_OFFERS_NAVIGATION_SOURCE) => {
    logEvent(Events.CLICKED_OFFER_FORM_NAVIGATION, {
      used: source,
      offerId: offer.id,
    })
  }

  const withHiddenOfferContext = (text: string, hiddenText: string) => (
    <>
      {text} <p className={styles['visually-hidden']}>{hiddenText}</p>
    </>
  )
  const offerContext = `de l’offre ${offer.name}`

  const getMenuItems = (): (DropdownProps['items'][number][number] & {
    icon: string
  })[] => {
    const editOffer = {
      text: 'Modifier l’offre',
      icon: penIcon,
      link: {
        to: editionOfferLink,
        onClick: () =>
          logOfferNavigation(
            INDIVIDUAL_OFFERS_NAVIGATION_SOURCE.ACTIONS_MENU_VIEW_OFFER
          ),
      },
    }
    const stocks = {
      text: 'Accéder aux stocks',
      icon: fullStockIcon,
      link: {
        to: editionStockLink,
        onClick: () =>
          logOfferNavigation(
            INDIVIDUAL_OFFERS_NAVIGATION_SOURCE.ACTIONS_MENU_EDIT_OFFER_STOCK
          ),
      },
    }
    const deactivateOffer = {
      text: 'Désactiver l’offre',
      icon: fullHideIcon,
      onClick: () => setIsDeactivationDialogOpen(true),
    }
    const linkHighlight = {
      text: 'Lier à un temps fort',
      icon: fullCalendarIcon,
      onClick: onClickLinkHighlight,
    }
    const viewOffer = {
      ...editOffer,
      text: 'Voir l’offre',
      link: { ...editOffer.link, to: viewOfferLink },
    }
    const defaultStocks = {
      ...stocks,
      text: isThing ? 'Stocks' : 'Dates et capacités',
    }

    switch (offerStatus) {
      case OfferStatus.DRAFT:
        return [
          editOffer,
          {
            text: 'Supprimer l’offre',
            icon: fullTrashIcon,
            onClick: () =>
              setIsConfirmDialogDeleteDraftOpen(
                !isConfirmDialogDeleteDraftOpen
              ),
          },
        ]
      case OfferStatus.SCHEDULED:
        return [editOffer, deactivateOffer]
      case OfferStatus.EXPIRED:
        return [
          editOffer,
          {
            ...stocks,
            text: 'Modifier la date limite',
            icon: fullCalendarIcon,
          },
        ]
      case OfferStatus.INACTIVE:
        return [
          editOffer,
          {
            text: 'Publier l’offre',
            icon: fullValidateIcon,
            onClick: () => updateOfferActiveStatus(true),
          },
        ]
      case OfferStatus.ACTIVE:
        return isThing
          ? [editOffer, stocks, deactivateOffer]
          : [editOffer, stocks, linkHighlight, deactivateOffer]
      case OfferStatus.PUBLISHED:
        return isThing
          ? [viewOffer, defaultStocks]
          : [editOffer, stocks, linkHighlight, deactivateOffer]
      case OfferStatus.SOLD_OUT:
        return [
          editOffer,
          { ...stocks, text: 'Ajouter du stock' },
          deactivateOffer,
        ]
      case OfferStatus.PENDING:
      case OfferStatus.REJECTED:
        return []
    }
  }

  return (
    <>
      <div className={styles['actions-column']}>
        {isViewOnlyStatus ? (
          <Button
            as="router-link"
            to={viewOfferLink}
            variant={ButtonVariant.SECONDARY}
            icon={fullShowIcon}
            iconAlt="Voir l’offre"
            size={ButtonSize.SMALL}
            color={ButtonColor.NEUTRAL}
            tooltip={withHiddenOfferContext('Voir l’offre', offer.name)}
            onClick={() =>
              logOfferNavigation(
                INDIVIDUAL_OFFERS_NAVIGATION_SOURCE.ACTIONS_MENU_VIEW_OFFER
              )
            }
          />
        ) : (
          <>
            {!isPendingOffer && !isArchivedOffer && (
              <Button
                color={
                  isCurrentHeadline ? ButtonColor.BRAND : ButtonColor.NEUTRAL
                }
                variant={ButtonVariant.SECONDARY}
                size={ButtonSize.SMALL}
                icon={
                  isCurrentHeadline && shouldDisplayHeadlineAction
                    ? fullStarIcon
                    : strokeStarIcon
                }
                onClick={onClickAddHeadlineOffer}
                tooltip={withHiddenOfferContext(
                  isCurrentHeadline
                    ? 'Ne plus mettre à la une'
                    : 'Mettre à la une',
                  `l’offre ${offer.name}`
                )}
                ref={headlineButtonTriggerRef}
              />
            )}

            <Dropdown
              label={`Voir les actions ${offerContext}`}
              trigger={
                <Button
                  variant={ButtonVariant.SECONDARY}
                  icon={fullThreeDotsIcon}
                  ref={dropdownTriggerRef}
                  size={ButtonSize.SMALL}
                  color={ButtonColor.NEUTRAL}
                  tooltip={withHiddenOfferContext(
                    'Voir les actions',
                    offerContext
                  )}
                />
              }
              align="end"
              items={[getMenuItems()]}
            />
          </>
        )}
      </div>
      <OfferHighlightModal
        isOpen={isHighlightModalOpen}
        onOpenChange={setIsHighlightModalOpen}
        offerId={offer.id}
        highlightRequests={highlightRequests}
        onSubmit={refreshOfferLists}
        refToFocusOnClose={dropdownTriggerRef}
      />
      <IndividualOfferDeactivationDialog
        isOpen={isDeactivationDialogOpen}
        onClose={() => setIsDeactivationDialogOpen(false)}
        onConfirm={() => updateOfferActiveStatus(false)}
        refToFocusOnClose={dropdownTriggerRef}
      />
      <DeleteOfferDialog
        isOpen={isConfirmDialogDeleteDraftOpen}
        onClose={closeDeleteDraftDialog}
        onConfirm={onConfirmDeleteDraftOffer}
        refToFocusOnClose={dropdownTriggerRef}
      />
      <SimpleModal
        iconPath={strokeStarIcon}
        title="Vous êtes sur le point de remplacer votre offre à la une par une nouvelle offre."
        isOpen={isConfirmDialogReplaceHeadlineOfferOpen}
        onClose={closeReplaceHeadlineOfferDialog}
        refToFocusOnClose={headlineButtonTriggerRef}
        actionButtons={[
          <Button
            onClick={closeReplaceHeadlineOfferDialog}
            variant={ButtonVariant.SECONDARY}
            color={ButtonColor.NEUTRAL}
            label="Annuler"
            key="cancel"
          />,
          <Button
            onClick={onConfirmReplaceHeadlineOffer}
            label="Confirmer"
            key="confirm"
          />,
        ]}
      />
      <HeadlineOfferImageDialogs
        offerId={offer.id}
        isFirstDialogOpen={isDialogForHeadlineOfferWithoutImageOpen}
        setIsFirstDialogOpen={setIsDialogForHeadlineOfferWithoutImageOpen}
        refToFocusOnClose={headlineButtonTriggerRef}
        onImageUploaded={(url) => onOfferImageUploaded?.(offer.id, url)}
      />
      <SoldOutHeadlineOfferDialog
        isOpen={isSoldOutHeadlineDialogOpen}
        onClose={() => setIsSoldOutHeadlineDialogOpen(false)}
        stockLink={editionStockLink}
        refToFocusOnClose={headlineButtonTriggerRef}
      />
    </>
  )
}
