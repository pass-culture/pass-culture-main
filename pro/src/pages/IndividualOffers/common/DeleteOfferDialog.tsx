import trashImage from '@/design-system/assets/trash.webp'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { SimpleModal } from '@/design-system/SimpleModal/SimpleModal'

type DeleteOfferDialogProps = {
  isOpen: boolean
  onClose: () => void
  onConfirm: () => void
  offerCount?: number
  refToFocusOnClose?: React.RefObject<HTMLElement | null>
}

export const DeleteOfferDialog = ({
  isOpen,
  onClose,
  onConfirm,
  offerCount = 1,
  refToFocusOnClose,
}: DeleteOfferDialogProps) => {
  const isMultiple = offerCount > 1

  return (
    <SimpleModal
      imageSrc={trashImage}
      title={
        isMultiple
          ? `Vous avez sélectionné ${offerCount} brouillons. Êtes-vous sûr de vouloir supprimer ces offres ?`
          : 'Êtes-vous sûr de vouloir supprimer votre offre brouillon ?'
      }
      isOpen={isOpen}
      onClose={onClose}
      refToFocusOnClose={refToFocusOnClose}
      actionButtons={[
        <Button
          onClick={onClose}
          variant={ButtonVariant.SECONDARY}
          color={ButtonColor.NEUTRAL}
          label="Annuler"
          key="cancel"
        />,
        <Button
          onClick={onConfirm}
          color={ButtonColor.DANGER}
          label={isMultiple ? 'Supprimer ces offres' : 'Supprimer cette offre'}
          key="confirm"
        />,
      ]}
    >
      <p>
        {isMultiple
          ? 'Dans ce cas, elles seront définitivement supprimées de votre espace. Cette action est irréversible.'
          : 'Dans ce cas, elle sera définitivement supprimée de votre espace. Cette action est irréversible.'}
      </p>
    </SimpleModal>
  )
}
