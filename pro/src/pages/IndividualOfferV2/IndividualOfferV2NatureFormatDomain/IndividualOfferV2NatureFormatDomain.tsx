import { FormProvider, useForm } from 'react-hook-form'
import { useNavigate } from 'react-router'
import useSWRImmutable from 'swr/immutable'

import { api } from '@/apiClient/api'
import { type FormatEnum, NatureEnum } from '@/apiClient/v1'
import { GET_NFD_QUERY_KEY } from '@/commons/config/swrQueryKeys'
import { useIndividualOfferContext } from '@/commons/context/IndividualOfferContext/IndividualOfferContext'
import { useAppDispatch } from '@/commons/hooks/useAppDispatch'
import { useAppSelector } from '@/commons/hooks/useAppSelector'
import { resetNFD, setFormat, setNature } from '@/commons/store/nfd/reducer'
import { ActionsBarSticky } from '@/components/ActionsBarSticky/ActionsBarSticky'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { MandatoryInfo } from '@/components/FormLayout/FormLayoutMandatoryInfo'
import { ScrollToFirstHookFormErrorAfterSubmit } from '@/components/ScrollToFirstErrorAfterSubmit/ScrollToFirstErrorAfterSubmit'
import { Button } from '@/design-system/Button/Button'
import {
  ButtonColor,
  ButtonVariant,
  IconPositionEnum,
} from '@/design-system/Button/types'
import { RadioButtonGroup } from '@/design-system/RadioButtonGroup/RadioButtonGroup'
import strokeBookIcon from '@/icons/stroke-book.svg'
import strokeCardsIcon from '@/icons/stroke-cards.svg'
import strokeEventsIcon from '@/icons/stroke-events.svg'
import strokeNumIcon from '@/icons/stroke-num.svg'
import strokeRightIcon from '@/icons/stroke-right.svg'
import { Spinner } from '@/ui-kit/Spinner/Spinner'

import styles from './IndividualOfferV2NatureFormatDomain.module.scss'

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
  const nfdQuery = useSWRImmutable([GET_NFD_QUERY_KEY], () =>
    api.getNatureFormatDomain()
  )
  const { offer } = useIndividualOfferContext()

  const nfd = useAppSelector((state) => state.nfd)
  const hasPendingNfd = !!nfd.nature && !!nfd.format
  const { nature: selectedNature, format: selectedFormat } = hasPendingNfd
    ? nfd
    : (offer ?? nfd)

  const form = useForm<NatureFormatFormValues>({
    defaultValues: { nature: selectedNature, format: selectedFormat },
  })
  const nature = form.watch('nature')
  const format = form.watch('format')

  const onSubmit = async (values: NatureFormatFormValues) => {
    if (!values.nature || !values.format) {
      return
    }

    if (values.nature === offer?.nature && values.format === offer?.format) {
      dispatch(resetNFD())
    } else {
      dispatch(setNature(values.nature))
      dispatch(setFormat(values.format))
    }

    await navigate(
      offer
        ? `/offre/individuelle/v2/${offer.id}/creation/description`
        : '/offre/individuelle/v2/creation/description'
    )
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
      <form onSubmit={form.handleSubmit(onSubmit)}>
        <ScrollToFirstHookFormErrorAfterSubmit />
        <MandatoryInfo />
        <FormLayout>
          <FormLayout.Section title="Nature et format">
            <FormLayout.Row lgSpaceAfter>
              <RadioButtonGroup
                name="nature"
                label="Sélectionnez la nature"
                variant="detailed"
                display="horizontal"
                sizing="hug"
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
              icon={strokeRightIcon}
              iconPosition={IconPositionEnum.RIGHT}
            />
          </ActionsBarSticky.Right>
        </ActionsBarSticky>
      </form>
    </FormProvider>
  )
}

// Below exports are used by react-router
// ts-unused-exports:disable-next-line
export const Component = IndividualOfferV2NatureFormatDomain
