import cn from 'classnames'
import { useId, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { mutate } from 'swr'

import { api } from '@/apiClient/api'
import {
  CollectiveOfferAllowedAction,
  CollectiveOfferDisplayedStatus,
  type GetCollectiveOfferResponseModel,
} from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { ContentLayout } from '@/app/App/layouts/ContentLayout/ContentLayout'
import { GET_COLLECTIVE_OFFER_QUERY_KEY } from '@/commons/config/swrQueryKeys'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { duplicateBookableOffer } from '@/commons/core/OfferEducational/utils/duplicateBookableOffer'
import { getCollectiveOfferLink } from '@/commons/core/OfferEducational/utils/getCollectiveOfferLink'
import { computeCollectiveOffersUrl } from '@/commons/core/Offers/utils/computeCollectiveOffersUrl'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { ensureSelectedPartnerVenue } from '@/commons/store/user/selectors'
import { FORMAT_DD_MM_YYYY } from '@/commons/utils/date'
import {
  isActionAllowedOnCollectiveOffer,
  isCollectiveOfferEditable,
} from '@/commons/utils/isActionAllowedOnCollectiveOffer'
import { pluralizeFr } from '@/commons/utils/pluralize'
import { withVenueHelpers } from '@/commons/utils/withVenueHelpers'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { ArchiveConfirmationModal } from '@/components/ArchiveConfirmationModal/ArchiveConfirmationModal'
import { CancelCollectiveBookingModal } from '@/components/CancelCollectiveBookingModal/CancelCollectiveBookingModal'
import { CollectiveStatusLabel } from '@/components/CollectiveStatusLabel/CollectiveStatusLabel'
import { EducationalInstitutionDetails } from '@/components/EducationalInstitutionDetails/EducationalInstitutionDetails'
import { SynchronizedProviderInformation } from '@/components/SynchronisedProviderInformation/SynchronizedProviderInformation'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonSize,
  ButtonVariant,
} from '@/design-system/Button/types'
import fullArchiveIcon from '@/icons/full-archive.svg'
import fullClearIcon from '@/icons/full-clear.svg'
import fullCopyIcon from '@/icons/full-duplicate.svg'
import fullEditIcon from '@/icons/full-edit.svg'
import fullShowIcon from '@/icons/full-show.svg'
import strokeCalendarIcon from '@/icons/stroke-calendar.svg'
import strokeClockIcon from '@/icons/stroke-clock.svg'
import strokeEuroIcon from '@/icons/stroke-euro.svg'
import strokeHomeIcon from '@/icons/stroke-home.svg'
import strokeLocationIcon from '@/icons/stroke-location.svg'
import strokeOfferIcon from '@/icons/stroke-offer.svg'
import strokeTeacherIcon from '@/icons/stroke-teacher.svg'
import strokeUserIcon from '@/icons/stroke-user.svg'
import { getLocation } from '@/pages/AdageIframe/app/components/OfferInfos/AdageOffer/AdageOfferDetailsSection/AdageOfferInfoSection'
import { BookableOfferTimeline } from '@/pages/CollectiveOffer/CollectiveOfferSummary/components/BookableOfferTimeline/BookableOfferTimeline'
import { DEFAULT_RECAP_VALUE } from '@/pages/CollectiveOffer/CollectiveOfferSummary/components/CollectiveOfferSummary/components/constants'
import { formatDateTime } from '@/pages/CollectiveOffer/CollectiveOfferSummary/components/CollectiveOfferSummary/components/utils/formatDatetime'
import { SvgIcon } from '@/ui-kit/SvgIcon/SvgIcon'

import { DetailItem } from '../components/DetailItem/DetailItem'
import styles from './BookableOfferSummary.module.scss'

export type BookableOfferSummaryProps = {
  offer: GetCollectiveOfferResponseModel
}

export const BookableOfferSummary = ({ offer }: BookableOfferSummaryProps) => {
  const imageCreditId = useId()
  const backBtnId = useId()
  const { logEvent } = useAnalytics()
  const snackBar = useSnackBar()
  const navigate = useNavigate()

  const archiveButtonRef = useRef<HTMLButtonElement>(null)
  const duplicateButtonRef = useRef<HTMLButtonElement>(null)
  const adagePreviewButtonRef = useRef<HTMLAnchorElement>(null)
  const cancelBookingButtonRef = useRef<HTMLButtonElement>(null)

  const [isArchiveModalOpen, setIsArchiveModalOpen] = useState(false)
  const [isCancelBookingModalOpen, setIsCancelBookingModalOpen] =
    useState(false)

  const selectedPartnerVenue = useAppSelector(ensureSelectedPartnerVenue)

  const cancelBooking = async () => {
    if (!offer.id) {
      snackBar.error('L’identifiant de l’offre n’est pas valide.')
      return
    }
    try {
      await api.cancelCollectiveOfferBooking({
        path: { offer_id: offer.id },
      })
      await mutate([GET_COLLECTIVE_OFFER_QUERY_KEY, offer.id])
      setIsCancelBookingModalOpen(false)
      snackBar.success(
        'Vous avez annulé la réservation de cette offre. Elle n’est donc plus visible sur ADAGE.',
        backBtnId
      )
    } catch {
      snackBar.error(
        'Une erreur est survenue lors de l’annulation de la réservation.'
      )
    }
  }

  const formatDateRangeWithTime = (): string => {
    const { startDatetime, endDatetime } = offer.collectiveStock || {}
    const venueDepartmentCode =
      offer.location?.location?.departmentCode ?? offer.venue.departementCode

    if (!startDatetime || !endDatetime) {
      return DEFAULT_RECAP_VALUE
    }

    const startDate = formatDateTime(
      startDatetime,
      FORMAT_DD_MM_YYYY,
      venueDepartmentCode
    )
    const endDate = formatDateTime(
      endDatetime,
      FORMAT_DD_MM_YYYY,
      venueDepartmentCode
    )
    const startTime = formatDateTime(
      startDatetime,
      "HH'h'mm",
      venueDepartmentCode
    )

    if (startDatetime === endDatetime) {
      return `Le ${startDate} - ${startTime}`
    }

    return `Du ${startDate} au ${endDate} - ${startTime}`
  }

  const archiveOffer = async () => {
    if (!offer.id) {
      snackBar.error('L’identifiant de l’offre n’est pas valide.')
      return
    }
    try {
      await api.patchCollectiveOffersArchive({ body: { ids: [offer.id] } })
      await mutate([GET_COLLECTIVE_OFFER_QUERY_KEY, offer.id])

      setIsArchiveModalOpen(false)

      snackBar.success('L’offre a bien été archivée', backBtnId)
    } catch {
      snackBar.error('Une erreur est survenue lors de l’archivage de l’offre')
    }
  }

  const isClosed = withVenueHelpers(selectedPartnerVenue).isClosed
  const canEditOffer = isCollectiveOfferEditable(offer)

  const { numberOfTickets, numberOfTeachers } = offer.collectiveStock || {}
  const numberOfParticipants = (numberOfTickets || 0) + (numberOfTeachers || 0)

  const canArchiveOffer = isActionAllowedOnCollectiveOffer(
    offer,
    CollectiveOfferAllowedAction.CAN_ARCHIVE
  )

  const canDuplicateOffer = isActionAllowedOnCollectiveOffer(
    offer,
    CollectiveOfferAllowedAction.CAN_DUPLICATE
  )

  const canPreviewOffer =
    offer.displayedStatus !== CollectiveOfferDisplayedStatus.DRAFT &&
    offer.displayedStatus !== CollectiveOfferDisplayedStatus.ARCHIVED

  const isBookingCancellable = isActionAllowedOnCollectiveOffer(
    offer,
    CollectiveOfferAllowedAction.CAN_CANCEL
  )

  const offerEditLink = getCollectiveOfferLink(
    offer.id,
    offer.displayedStatus,
    true
  )

  const location = offer.location
    ? getLocation(offer.location, true)
    : 'Localisation à déterminer avec l’enseignant'

  const postalCode = offer.institution?.postalCode
    ? `- ${offer.institution.postalCode}`
    : ''
  return (
    <ContentLayout>
      <div className={styles['content']}>
        <div className={styles['header-container']}>
          <div className={styles['title-wrapper']}>
            <h1 className={styles['title']}>{offer.name}</h1>
          </div>
          <div className={styles['header-status']}>
            <CollectiveStatusLabel
              offerDisplayedStatus={offer.displayedStatus}
            />
          </div>
        </div>
        {offer.provider?.name && (
          <div className={styles['banner-container']}>
            <SynchronizedProviderInformation
              providerName={offer.provider.name}
            />
          </div>
        )}
        <div className={styles['header-description']}>
          <div>
            {offer.imageUrl ? (
              <figure className={styles['image-credit']}>
                <img
                  alt={
                    offer.imageAlternativeText ||
                    `Illustration de l'offre "${offer.name}"`
                  }
                  src={offer.imageUrl}
                  className={styles['image-preview']}
                  aria-describedby={
                    offer.imageCredit ? imageCreditId : undefined
                  }
                />
                {offer.imageCredit ? (
                  <figcaption id={imageCreditId}>
                    <p className={styles['image-credit-text']}>
                      Crédit image : {offer.imageCredit}
                    </p>
                  </figcaption>
                ) : null}
              </figure>
            ) : (
              <div
                className={cn(
                  styles['default-preview'],
                  styles['image-preview']
                )}
              >
                <SvgIcon
                  alt={offer.name}
                  src={strokeOfferIcon}
                  className={styles['default-preview-icon']}
                />
              </div>
            )}
          </div>
          <div className={styles['header-description-info']}>
            <dl className={styles['detail-list']}>
              <DetailItem>
                <p>n°{offer.id}</p>
              </DetailItem>
              <DetailItem alt={offer.venue.publicName} src={strokeHomeIcon}>
                <p>Proposé par {offer.venue.publicName}</p>
              </DetailItem>
              <DetailItem alt={'Date de l’offre'} src={strokeCalendarIcon}>
                <p>{formatDateRangeWithTime()}</p>
              </DetailItem>
              <DetailItem
                alt="Établissement scolaire où se déroule l’offre"
                src={strokeTeacherIcon}
              >
                <p>
                  {offer.institution?.institutionType && offer.institution.name
                    ? `${offer.institution.institutionType} ${offer.institution.name} ${postalCode}`
                    : DEFAULT_RECAP_VALUE}
                </p>
              </DetailItem>
              <DetailItem alt="Nombre de participants" src={strokeUserIcon}>
                <p>
                  {numberOfParticipants
                    ? `${numberOfParticipants} ${pluralizeFr(numberOfParticipants, 'participant', 'participants')}`
                    : DEFAULT_RECAP_VALUE}
                </p>
              </DetailItem>
              <DetailItem alt="Prix de l’offre" src={strokeEuroIcon}>
                <p>
                  {offer.collectiveStock?.price ||
                  offer.collectiveStock?.price === 0
                    ? `${offer.collectiveStock.price} ${pluralizeFr(offer.collectiveStock.price, 'euro', 'euros')}`
                    : DEFAULT_RECAP_VALUE}
                </p>
              </DetailItem>
              <DetailItem alt="Adresse de l’offre" src={strokeLocationIcon}>
                <p>{location}</p>
              </DetailItem>
              <DetailItem
                alt="Date limite de réservation"
                src={strokeClockIcon}
              >
                <p>Date limite de réservation : </p>
                <p>
                  {offer.collectiveStock?.bookingLimitDatetime
                    ? formatDateTime(
                        offer.collectiveStock.bookingLimitDatetime,
                        FORMAT_DD_MM_YYYY,
                        offer.venue.departementCode
                      )
                    : DEFAULT_RECAP_VALUE}
                </p>
              </DetailItem>
            </dl>
            <div className={styles['header-actions']}>
              <span className={styles['header-actions-title']}>Actions</span>
              <ul>
                {canEditOffer && !isClosed && (
                  <li className={styles['header-actions-item']}>
                    <Button
                      as="router-link"
                      variant={ButtonVariant.SECONDARY}
                      color={ButtonColor.NEUTRAL}
                      size={ButtonSize.SMALL}
                      to={offerEditLink}
                      aria-label={'Modifier l’offre'}
                      icon={fullEditIcon}
                      label="Modifier"
                    />
                  </li>
                )}

                {canPreviewOffer && (
                  <li className={styles['header-actions-item']}>
                    <Button
                      as="router-link"
                      variant={ButtonVariant.SECONDARY}
                      color={ButtonColor.NEUTRAL}
                      size={ButtonSize.SMALL}
                      to={`/offre/${offer.id}/collectif/apercu`}
                      icon={fullShowIcon}
                      ref={adagePreviewButtonRef}
                      label="Aperçu"
                    />
                  </li>
                )}

                {canDuplicateOffer && !isClosed && (
                  <li className={styles['header-actions-item']}>
                    <Button
                      variant={ButtonVariant.SECONDARY}
                      color={ButtonColor.NEUTRAL}
                      size={ButtonSize.SMALL}
                      icon={fullCopyIcon}
                      onClick={async () => {
                        logEvent(Events.CLICKED_DUPLICATE_BOOKABLE_OFFER, {
                          offerId: offer.id,
                          offerStatus: offer.displayedStatus,
                          offerType: 'collective',
                        })
                        await duplicateBookableOffer(
                          navigate,
                          snackBar,
                          offer.id,
                          selectedPartnerVenue
                        )
                      }}
                      ref={duplicateButtonRef}
                      label="Dupliquer"
                    />
                  </li>
                )}
                {canArchiveOffer && !isClosed && (
                  <li>
                    <Button
                      onClick={() => setIsArchiveModalOpen(true)}
                      icon={fullArchiveIcon}
                      variant={ButtonVariant.SECONDARY}
                      color={ButtonColor.DANGER}
                      size={ButtonSize.SMALL}
                      ref={archiveButtonRef}
                      label="Archiver"
                    />
                  </li>
                )}
                {isBookingCancellable && !isClosed && (
                  <li>
                    <Button
                      icon={fullClearIcon}
                      variant={ButtonVariant.SECONDARY}
                      color={ButtonColor.DANGER}
                      size={ButtonSize.SMALL}
                      onClick={() => setIsCancelBookingModalOpen(true)}
                      ref={cancelBookingButtonRef}
                      label="Annuler la réservation"
                    />
                  </li>
                )}
              </ul>
            </div>
          </div>
        </div>
        <div className={styles['offer-details']}>
          <div
            className={
              offer.institution
                ? styles['timeline-container']
                : styles['partial-timeline-container']
            }
          >
            <BookableOfferTimeline offer={offer} />
          </div>
          {offer.institution && (
            <EducationalInstitutionDetails
              educationalInstitution={offer.institution}
              educationalRedactor={offer.booking?.educationalRedactor}
              teacher={offer.teacher}
              newLayout
            />
          )}
        </div>
        <ActionsBarSticky isEmbedded>
          <ActionsBarSticky.Left>
            <Button
              id={backBtnId}
              as="router-link"
              to={computeCollectiveOffersUrl({})}
              label="Retour à la liste des offres"
            />
          </ActionsBarSticky.Left>
        </ActionsBarSticky>
        <ArchiveConfirmationModal
          onDismiss={() => setIsArchiveModalOpen(false)}
          onValidate={archiveOffer}
          offer={offer}
          isDialogOpen={isArchiveModalOpen}
        />
        <CancelCollectiveBookingModal
          onDismiss={() => setIsCancelBookingModalOpen(false)}
          onValidate={cancelBooking}
          isDialogOpen={isCancelBookingModalOpen}
        />
      </div>
    </ContentLayout>
  )
}
