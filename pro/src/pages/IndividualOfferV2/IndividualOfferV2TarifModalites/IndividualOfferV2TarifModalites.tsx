import type { SubmitEvent } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import {
  INDIVIDUAL_OFFER_WIZARD_STEP_IDS,
  OFFER_WIZARD_MODE,
} from '@/commons/core/Offers/constants'
import { getIndividualOfferUrl } from '@/commons/core/Offers/utils/getIndividualOfferUrl'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import strokeLeftIcon from '@/icons/stroke-left.svg'
import strokeRightIcon from '@/icons/stroke-right.svg'

const IndividualOfferV2TarifModalites = () => {
  const { offer } = useIndividualOfferContext()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const isOnboarding = pathname.includes('onboarding')

  // temporary, waiting for tarifs to be implemented
  const handleSubmit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault()
    void navigate(
      getIndividualOfferUrl({
        offerId: offer?.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.SUMMARY_V2,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })
    )
  }

  const handlePreviousStep = () => {
    void navigate(
      getIndividualOfferUrl({
        offerId: offer?.id,
        step: INDIVIDUAL_OFFER_WIZARD_STEP_IDS.DESCRIPTION_V2,
        mode: OFFER_WIZARD_MODE.CREATION,
        isOnboarding,
      })
    )
  }

  return (
    <form onSubmit={handleSubmit}>
      <FormLayout>
        <FormLayout.Section title="Tarif et modalités">
          <FormLayout.Row>
            Cette étape est en cours de construction.
          </FormLayout.Row>
        </FormLayout.Section>
      </FormLayout>
      <ActionsBarSticky hasSideNav={false} isEmbedded>
        <ActionsBarSticky.Left>
          <Button
            color={ButtonColor.NEUTRAL}
            variant={ButtonVariant.SECONDARY}
            onClick={handlePreviousStep}
            label="Étape précédente"
            icon={strokeLeftIcon}
            iconPosition={IconPositionEnum.LEFT}
          />
        </ActionsBarSticky.Left>
        <ActionsBarSticky.Right>
          <Button
            type="submit"
            color={ButtonColor.BRAND}
            variant={ButtonVariant.PRIMARY}
            label="Enregistrer et continuer"
            icon={strokeRightIcon}
            iconPosition={IconPositionEnum.RIGHT}
          />
        </ActionsBarSticky.Right>
      </ActionsBarSticky>
    </form>
  )
}

// ts-unused-exports:disable-next-line
export const Component = IndividualOfferV2TarifModalites
