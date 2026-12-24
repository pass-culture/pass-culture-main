import { useId } from 'react'

import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { SimpleModal } from '@/design-system/SimpleModal/SimpleModal'

import alertErrorSign from './assets/alert-error-sign.webp'

type SoldOutHeadlineOfferDialogProps = {
  isOpen: boolean
  onClose: () => void
  stockLink: string
  refToFocusOnClose: React.RefObject<HTMLButtonElement | null>
}

export const SoldOutHeadlineOfferDialog = ({
  isOpen,
  onClose,
  stockLink,
  refToFocusOnClose,
}: SoldOutHeadlineOfferDialogProps) => {
  const descriptionId = useId()

  return (
    <SimpleModal
      imageSrc={alertErrorSign}
      title="Ajoutez du stock pour mettre votre offre à la une"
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
          as="router-link"
          to={stockLink}
          label="Ajouter du stock"
          key="stock"
        />,
      ]}
    >
      <p id={descriptionId}>
        Pour être à la une, votre offre doit pouvoir être réservable sur
        l’application.
      </p>
    </SimpleModal>
  )
}
