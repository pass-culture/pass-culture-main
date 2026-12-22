import { useActiveFeature } from '@/commons/hooks/useActiveFeature'
import fileDrawerImage from '@/design-system/assets/file-drawer.webp'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { SimpleModal } from '@/design-system/SimpleModal/SimpleModal'

import styles from './IndividualOfferDeactivationDialog.module.scss'

type IndividualOfferDeactivationDialogProps = {
  isOpen: boolean
  onClose: () => void
  onConfirm: () => void
  offerCount?: number
  refToFocusOnClose?: React.RefObject<HTMLElement | null>
}

export const IndividualOfferDeactivationDialog = ({
  isOpen,
  onClose,
  onConfirm,
  offerCount = 1,
  refToFocusOnClose,
}: IndividualOfferDeactivationDialogProps) => {
  const isIndividualOffersListV2Enabled = useActiveFeature(
    'WIP_INDIVIDUAL_OFFERS_LIST_V2'
  )
  const reactivationLocation = isIndividualOffersListV2Enabled
    ? 'l’onglet « Archivées »'
    : 'votre liste d’offres'

  const isMultiple = offerCount > 1

  return (
    <SimpleModal
      imageSrc={fileDrawerImage}
      title={
        isMultiple
          ? `Vous avez sélectionné ${offerCount} offres. Êtes-vous sûr de vouloir désactiver ces offres ?`
          : 'Êtes-vous sûr de vouloir désactiver votre offre ?'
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
          label={isMultiple ? 'Désactiver les offres' : 'Désactiver l’offre'}
          key="confirm"
        />,
      ]}
    >
      <div className={styles.description}>
        <p>
          {isMultiple
            ? 'En désactivant ces offres, elles ne seront plus visibles ni réservables.'
            : 'En désactivant votre offre, elle ne sera plus visible ni réservable.'}{' '}
          Les réservations en cours restent valides.
        </p>
        <p>
          {isMultiple
            ? `Vous pourrez les réactiver à tout moment depuis ${reactivationLocation}.`
            : `Vous pourrez la réactiver à tout moment depuis ${reactivationLocation}.`}
        </p>
      </div>
    </SimpleModal>
  )
}
