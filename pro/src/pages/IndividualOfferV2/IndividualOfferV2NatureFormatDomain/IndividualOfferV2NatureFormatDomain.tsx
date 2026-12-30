import { useState } from 'react'
import { FormProvider, useForm } from 'react-hook-form'
import { useNavigate } from 'react-router'
import { useSWRConfig } from 'swr'
import useSWRImmutable from 'swr/immutable'

import { api } from '@/apiClient/api'
import { getHumanReadableApiError } from '@/apiClient/helpers'
import { type FormatEnum, NatureEnum } from '@/apiClient/v1'
import {
  GET_NFD_QUERY_KEY,
  GET_OFFER_QUERY_KEY,
  GET_STOCKS_QUERY_KEY,
} from '@/commons/config/swrQueryKeys'
import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import { useAppDispatch } from '@/commons/hooks/useAppDispatch'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { useSnackBar } from '@/commons/hooks/useSnackBar'
import { resetNFD, setFormat, setNature } from '@/commons/store/nfd/reducer'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { MandatoryInfo } from '@/components/FormLayout/FormLayoutMandatoryInfo'
import { ScrollToFirstHookFormErrorAfterSubmit } from '@/components/ScrollToFirstErrorAfterSubmit/ScrollToFirstErrorAfterSubmit'
import alertErrorSign from '@/design-system/assets/alert-error-sign.webp'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import { RadioButtonGroup } from '@/design-system/RadioButtonGroup/RadioButtonGroup'
import { SimpleModal } from '@/design-system/SimpleModal/SimpleModal'
import strokeBookIcon from '@/icons/stroke-book.svg'
import strokeCardsIcon from '@/icons/stroke-cards.svg'
import strokeEventsIcon from '@/icons/stroke-events.svg'
import strokeNumIcon from '@/icons/stroke-num.svg'
import strokeRightIcon from '@/icons/stroke-right.svg'
import { Spinner } from '@/ui-kit/Spinner/Spinner'

import styles from './IndividualOfferV2NatureFormatDomain.module.scss'
import { resetOfferForNewNfd } from './resetOfferForNewNfd'

const natureIcon: Record<NatureEnum, string> = {
  [NatureEnum.BIEN]: strokeBookIcon,
  [NatureEnum.CARTE_ABONNEMENT]: strokeCardsIcon,
  [NatureEnum.EVENEMENT]: strokeEventsIcon,
  [NatureEnum.NUMERIQUE]: strokeNumIcon,
}

type NatureFormatFormValues = {
  nature: NatureEnum | null
  format: FormatEnum | null
}

const IndividualOfferV2NatureFormatDomain = (): JSX.Element => {
  const navigate = useNavigate()
  const dispatch = useAppDispatch()
  const snackBar = useSnackBar()
  const { mutate } = useSWRConfig()
  const [isResetDialogOpen, setIsResetDialogOpen] = useState(false)
  const nfdQuery = useSWRImmutable([GET_NFD_QUERY_KEY], () =>
    api.getNatureFormatDomain()
  )
  const { offer } = useIndividualOfferContext()

  const nfd = useAppSelector((state) => state.nfd)
  const selection = offer ?? nfd

  const form = useForm<NatureFormatFormValues>({
    defaultValues: { nature: selection.nature, format: selection.format },
  })
  const nature = form.watch('nature')
  const format = form.watch('format')
  const { isSubmitting } = form.formState
  const descriptionPath = offer
    ? `/offre/individuelle/v2/${offer.id}/creation/description`
    : '/offre/individuelle/v2/creation/description'

  const closeResetDialog = () => {
    if (!isSubmitting) {
      setIsResetDialogOpen(false)
    }
  }

  const onSubmit = async (
    { nature, format }: NatureFormatFormValues,
    resetConfirmed = false
  ) => {
    if (!nature || !format) {
      return
    }

    if (!offer) {
      dispatch(setNature(nature))
      dispatch(setFormat(format))
      await navigate(descriptionPath)
      return
    }

    if (nature !== offer.nature || format !== offer.format) {
      if (!resetConfirmed) {
        setIsResetDialogOpen(true)
        return
      }

      const offerKey = [GET_OFFER_QUERY_KEY, offer.id]
      try {
        await mutate([GET_STOCKS_QUERY_KEY, offer.id], undefined, {
          revalidate: false,
        })
        await mutate(offerKey, resetOfferForNewNfd(offer, nature, format), {
          revalidate: false,
        })
      } catch (error) {
        setIsResetDialogOpen(false)
        snackBar.error(
          getHumanReadableApiError(
            error,
            'Une erreur est survenue lors de la réinitialisation du brouillon.'
          )
        )
        // Stocks or the thumbnail may already have been deleted.
        await mutate(offerKey)
        return
      }
    }

    dispatch(resetNFD())
    await navigate(descriptionPath)
  }

  if (!nfdQuery.data) {
    return <Spinner />
  }

  const natures = nfdQuery.data

  const natureOptions = natures
    .map((item) => ({
      ...form.register('nature', {
        required: 'Veuillez sélectionner une nature',
        onChange: () => {
          form.unregister('format')
        },
      }),
      label: item.label,
      value: item.nature,
      checked: nature === item.nature,
      asset: {
        variant: 'icon' as const,
        src: natureIcon[item.nature],
      },
    }))
    .sort((a, b) => a.label.localeCompare(b.label, 'fr'))

  const formatOptions =
    natures
      .find((item) => item.nature === nature)
      ?.formats.map((item) => ({
        ...form.register('format', {
          required: 'Veuillez sélectionner un format',
        }),
        sizing: 'hug' as const,
        label: item.label,
        value: item.format,
        checked: format === item.format,
      }))
      .sort((a, b) => a.label.localeCompare(b.label, 'fr')) ?? []

  return (
    <FormProvider {...form}>
      <form onSubmit={form.handleSubmit((values) => onSubmit(values))}>
        <ScrollToFirstHookFormErrorAfterSubmit />
        <MandatoryInfo />
        <FormLayout>
          <FormLayout.Section title="Nature et format">
            <FormLayout.Row lgSpaceAfter>
              <RadioButtonGroup
                name="nature"
                label="Sélectionnez la nature"
                variant="detailed"
                display="grid"
                error={form.formState.errors.nature?.message}
                options={natureOptions}
              />
            </FormLayout.Row>
            <FormLayout.Row>
              {nature && (
                <div className={styles['format']}>
                  <RadioButtonGroup
                    name="format"
                    label="Sélectionnez le format"
                    variant="detailed"
                    display="horizontal"
                    sizing="hug"
                    error={form.formState.errors.format?.message}
                    options={formatOptions}
                  />
                </div>
              )}
            </FormLayout.Row>
          </FormLayout.Section>
        </FormLayout>
        <ActionsBarSticky hasSideNav={false} isEmbedded={true}>
          <ActionsBarSticky.Left>
            <Button
              as="router-link"
              to="/accueil"
              color={ButtonColor.NEUTRAL}
              variant={ButtonVariant.SECONDARY}
              label="Annuler et quitter"
            />
          </ActionsBarSticky.Left>

          <ActionsBarSticky.Right>
            <Button
              type="submit"
              color={ButtonColor.BRAND}
              variant={ButtonVariant.PRIMARY}
              label="Étape suivante"
              disabled={isSubmitting}
              icon={strokeRightIcon}
              iconPosition={IconPositionEnum.RIGHT}
            />
          </ActionsBarSticky.Right>
        </ActionsBarSticky>
      </form>
      <SimpleModal
        title="Vous êtes sur le point de modifier une caractéristique de votre offre"
        isOpen={isResetDialogOpen}
        onClose={closeResetDialog}
        imageSrc={alertErrorSign}
        actionButtons={[
          <Button
            key="cancel"
            label="Ignorer la modification"
            variant={ButtonVariant.SECONDARY}
            color={ButtonColor.NEUTRAL}
            onClick={closeResetDialog}
            disabled={isSubmitting}
          />,
          <Button
            key="confirm"
            label="Confirmer la modification"
            color={ButtonColor.DANGER}
            onClick={form.handleSubmit((values) => onSubmit(values, true))}
            isLoading={isSubmitting}
            disabled={isSubmitting}
          />,
        ]}
      >
        Cette modification réinitialisera les étapes déjà complétées. Vous
        devrez remplir à nouveau les informations concernées.
      </SimpleModal>
    </FormProvider>
  )
}

// Below exports are used by react-router
// ts-unused-exports:disable-next-line
export const Component = IndividualOfferV2NatureFormatDomain
