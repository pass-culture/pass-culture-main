import { useRef, useState } from 'react'
import { useSWRConfig } from 'swr'

import { api } from '@/apiClient/api'
import {
  type GetIndividualOfferResponseModelV2,
  OfferStatus,
} from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { GET_OFFER_QUERY_KEY } from '@/commons/config/swrQueryKeys'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { formatDateTimeParts, isDateValid } from '@/commons/utils/date'
import { IndividualOfferDeactivationDialog } from '@/components/IndividualOfferDeactivationDialog/IndividualOfferDeactivationDialog'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { SimpleModal } from '@/design-system/SimpleModal/SimpleModal'
import fullHideIcon from '@/icons/full-hide.svg'
import strokeCheckIcon from '@/icons/stroke-check.svg'

export interface StatusToggleButtonProps {
  offer: GetIndividualOfferResponseModelV2
}

export const StatusToggleButton = ({ offer }: StatusToggleButtonProps) => {
  const snackBar = useSnackBar()
  const { mutate } = useSWRConfig()
  const { logEvent } = useAnalytics()
  const toggleButtonRef = useRef<HTMLButtonElement>(null)
  const [isDeactivationDialogOpen, setIsDeactivationDialogOpen] =
    useState(false)

  const isPublicationDateInFuture =
    isDateValid(offer.publicationDate) &&
    new Date(offer.publicationDate) > new Date()
  const [
    isPublicationConfirmationModalOpen,
    setIsPublicationConfirmationModalOpen,
  ] = useState(false)

  const { date: publicationDate, time: publicationTime } = formatDateTimeParts(
    offer.publicationDate
  )

  const toggleOfferActiveStatus = async () => {
    if (
      isPublicationDateInFuture &&
      !offer.isActive &&
      !isPublicationConfirmationModalOpen
    ) {
      setIsPublicationConfirmationModalOpen(true)
      return
    }

    try {
      await api.patchOffersActiveStatus({
        body: { ids: [offer.id], isActive: !offer.isActive },
      })
      await mutate([GET_OFFER_QUERY_KEY, offer.id])
      snackBar.success(
        `L’offre a bien été ${offer.isActive ? 'mise en pause' : 'publiée'}.`
      )
      if (isPublicationConfirmationModalOpen) {
        logEvent(Events.CLICKED_PUBLISH_FUTURE_OFFER_EARLIER, {
          offerId: offer.id,
          offerType: 'individual',
        })
      }
    } catch {
      snackBar.error(
        'Une erreur est survenue, veuillez réessayer ultérieurement.'
      )
    } finally {
      setIsPublicationConfirmationModalOpen(false)
      setIsDeactivationDialogOpen(false)
    }
  }

  return (
    <>
      <IndividualOfferDeactivationDialog
        isOpen={isDeactivationDialogOpen}
        onClose={() => setIsDeactivationDialogOpen(false)}
        onConfirm={toggleOfferActiveStatus}
        refToFocusOnClose={toggleButtonRef}
      />
      <SimpleModal
        title={`Attention, vous allez publier une offre programmée pour le ${publicationDate} à ${publicationTime}.`}
        isOpen={isPublicationConfirmationModalOpen}
        onClose={() => setIsPublicationConfirmationModalOpen(false)}
        actionButtons={[
          <Button
            onClick={() => setIsPublicationConfirmationModalOpen(false)}
            variant={ButtonVariant.SECONDARY}
            color={ButtonColor.NEUTRAL}
            label="Annuler"
            key="cancel"
          />,
          <Button
            onClick={toggleOfferActiveStatus}
            label="Confirmer la publication"
            key="confirm"
          />,
        ]}
      >
        <p>Êtes-vous sûr de vouloir continuer ?</p>
      </SimpleModal>

      <Button
        ref={toggleButtonRef}
        variant={ButtonVariant.TERTIARY}
        color={ButtonColor.NEUTRAL}
        disabled={[OfferStatus.PENDING, OfferStatus.REJECTED].includes(
          offer.status
        )}
        onClick={() =>
          offer.isActive
            ? setIsDeactivationDialogOpen(true)
            : toggleOfferActiveStatus()
        }
        icon={
          offer.status === OfferStatus.INACTIVE ? strokeCheckIcon : fullHideIcon
        }
        label={
          offer.status === OfferStatus.INACTIVE ? 'Publier' : 'Mettre en pause'
        }
      />
    </>
  )
}
