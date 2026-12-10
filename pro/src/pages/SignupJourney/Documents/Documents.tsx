import { useAnalytics } from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import { SIGNUP_STEP_IDS } from '@/components/SignupStepper/constants'
import { Button } from '@/design-system/Button/Button'
import { ButtonVariant } from '@/design-system/Button/types'

import commonStyles from '../SignupJourney.module.scss'

export const Documents = (): JSX.Element => {
  const { logEvent } = useAnalytics()

  return (
    <>
      <h1 className={commonStyles['title']}>Vos justificatifs</h1>
      <p className={commonStyles['subheading-description']}>
        Ces éléments nous permettent d’évaluer votre éligibilité au pass
        Culture. Les champs suivis d’un * sont obligatoires.
      </p>

      <div className={commonStyles['next-actions']}>
        <Button
          as="router-link"
          to="/inscription/structure/activite"
          label="Retour"
          variant={ButtonVariant.SECONDARY}
          onClick={() => {
            logEvent(Events.CLICKED_ONBOARDING_FORM_NAVIGATION, {
              from: location.pathname,
              to: SIGNUP_STEP_IDS.ACTIVITY,
              used: 'Retour',
            })
          }}
          // disabled={methods.formState.isSubmitting}
        />
        <Button
          type="submit"
          label="Continuer"
          onClick={() => {
            logEvent(Events.CLICKED_ONBOARDING_FORM_NAVIGATION, {
              from: location.pathname,
              to: SIGNUP_STEP_IDS.VALIDATION,
              used: 'Continuer',
            })
          }}
          // disabled={methods.formState.isSubmitting}
        />
      </div>
    </>
  )
}

// Lazy-loaded by react-router
// ts-unused-exports:disable-next-line
export const Component = Documents
