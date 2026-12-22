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
  return (
    <SimpleModal
      imageSrc={alertErrorSign}
      title="Ajoutez du stock pour mettre votre offre à la une"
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
          as="router-link"
          to={stockLink}
          label="Ajouter du stock"
          key="stock"
        />,
      ]}
    >
      <p>
        Pour être à la une, votre offre doit pouvoir être réservable sur
        l’application.
      </p>
    </SimpleModal>
  )
}
