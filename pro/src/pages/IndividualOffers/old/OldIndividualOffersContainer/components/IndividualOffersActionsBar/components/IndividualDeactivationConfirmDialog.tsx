import { useAnalytics } from 'app/App/analytics/firebase'
import { Events } from 'commons/core/FirebaseEvents/constants'
import { IndividualOfferDeactivationDialog } from 'components/IndividualOfferDeactivationDialog/IndividualOfferDeactivationDialog'

export interface DeactivationConfirmDialogProps {
  areAllOffersSelected: boolean
  isSingleOffer: boolean
  onCancel: () => void
  onConfirm: () => void
  isDialogOpen: boolean
  refToFocusOnClose?: React.RefObject<HTMLElement | null>
}

export const IndividualDeactivationConfirmDialog = ({
  areAllOffersSelected,
  onCancel,
  isSingleOffer,
  onConfirm,
  isDialogOpen,
  refToFocusOnClose,
}: DeactivationConfirmDialogProps): JSX.Element => {
  const { logEvent } = useAnalytics()
  const handleCancel = () => {
    logEvent(Events.CLICKED_CANCELED_SELECTED_OFFERS, {
      has_selected_all_offers: areAllOffersSelected,
    })
    onCancel()
  }
  const handleConfirm = () => {
    logEvent(Events.CLICKED_DISABLED_SELECTED_OFFERS, {
      has_selected_all_offers: areAllOffersSelected,
    })
    onConfirm()
  }

  return (
    <IndividualOfferDeactivationDialog
      isOpen={isDialogOpen}
      onClose={handleCancel}
      onConfirm={handleConfirm}
      isMultiple={!isSingleOffer}
      refToFocusOnClose={refToFocusOnClose}
    />
  )
}
