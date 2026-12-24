import { useId } from 'react'

import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { SimpleModal } from '@/design-system/SimpleModal/SimpleModal'

import trashImage from './assets/trash.webp'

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
  const descriptionId = useId()
  const isMultiple = offerCount > 1

  return (
    <SimpleModal
      imageSrc={trashImage}
      title={
        isMultiple
          ? `Vous avez sélectionné ${offerCount} brouillons. Êtes-vous sûr de vouloir supprimer ces offres ?`
          : 'Êtes-vous sûr de vouloir supprimer votre offre ?'
      }
      isOpen={isOpen}
      onClose={onClose}
      ariaDescribedBy={descriptionId}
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
      <p id={descriptionId}>
        {isMultiple
          ? 'Dans ce cas, elles seront définitivement supprimées de votre espace. Cette action est irréversible.'
          : 'Dans ce cas, elle sera définitivement supprimée de votre espace. Cette action est irréversible.'}
      </p>
    </SimpleModal>
  )
}
