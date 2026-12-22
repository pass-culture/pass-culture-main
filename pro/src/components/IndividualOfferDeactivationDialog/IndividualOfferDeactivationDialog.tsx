import { useId } from 'react'

import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { SimpleModal } from '@/design-system/SimpleModal/SimpleModal'

import fileDrawerImage from './assets/file-drawer.webp'
import styles from './IndividualOfferDeactivationDialog.module.scss'

type IndividualOfferDeactivationDialogProps = {
  isOpen: boolean
  onClose: () => void
  onConfirm: () => void
  isMultiple?: boolean
  refToFocusOnClose?: React.RefObject<HTMLElement | null>
}

export const IndividualOfferDeactivationDialog = ({
  isOpen,
  onClose,
  onConfirm,
  isMultiple = false,
  refToFocusOnClose,
}: IndividualOfferDeactivationDialogProps) => {
  const descriptionId = useId()

  return (
    <SimpleModal
      imageSrc={fileDrawerImage}
      title={
        isMultiple
          ? 'Êtes-vous sûr de vouloir désactiver ces offres ?'
          : 'Êtes-vous sûr de vouloir désactiver votre offre ?'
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
          label={isMultiple ? 'Désactiver les offres' : 'Désactiver l’offre'}
          key="confirm"
        />,
      ]}
    >
      <div id={descriptionId} className={styles.description}>
        <p>
          {isMultiple
            ? 'En désactivant ces offres, elles ne seront plus visibles ni réservables.'
            : 'En désactivant votre offre, elle ne sera plus visible ni réservable.'}{' '}
          Les réservations en cours restent valides.
        </p>
        <p>
          {isMultiple
            ? 'Vous pourrez les réactiver à tout moment depuis l’onglet « Archivées ».'
            : 'Vous pourrez la réactiver à tout moment depuis l’onglet « Archivées ».'}
        </p>
      </div>
    </SimpleModal>
  )
}
