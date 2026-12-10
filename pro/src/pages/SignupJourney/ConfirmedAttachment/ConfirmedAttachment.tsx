import { useNavigate } from 'react-router'

import { useAnalytics } from '@/app/App/analytics/firebase'
import { getUserDefaultPath } from '@/app/AppRouter/utils/getUserDefaultPath'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { SIGNUP_STEP_IDS } from '@/components/SignupStepper/constants'
import { Button } from '@/design-system/Button/Button'
import { ButtonVariant } from '@/design-system/Button/types'

import { SignupJourneyAction } from '../constants'
import commonStyles from '../SignupJourney.module.scss'
import styles from './ConfirmedAttachment.module.scss'

export const ConfirmedAttachment = (): JSX.Element => {
  const { logEvent } = useAnalytics()
  const navigate = useNavigate()

  const logNavigation = () => {
    logEvent(Events.CLICKED_ONBOARDING_FORM_NAVIGATION, {
      to: SIGNUP_STEP_IDS.COMPLETED,
      used: SignupJourneyAction.WaitingLinkButton,
    })

    void navigate(getUserDefaultPath())
  }
  return (
    <>
      <div>
        <h1 className={commonStyles['title']}>Votre demande a été envoyée</h1>
        <p className={styles['subheading-description']}>
          Nos équipes valideront votre rattachement par email. Vous aurez alors
          accès à l'ensemble des fonctionnalités du pass Culture Pro.
        </p>
      </div>
      <Button
        onClick={logNavigation}
        variant={ButtonVariant.PRIMARY}
        label="Accéder à mon espace"
      />
    </>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = ConfirmedAttachment
