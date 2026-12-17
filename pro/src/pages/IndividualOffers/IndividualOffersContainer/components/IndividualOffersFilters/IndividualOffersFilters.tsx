import { zodResolver } from '@hookform/resolvers/zod'
import { FormLayout } from 'components/FormLayout/FormLayout'
import { Button } from 'design-system/Button/Button'
import { ButtonColor, ButtonVariant } from 'design-system/Button/types'
import { CheckboxGroup } from 'design-system/CheckboxGroup/CheckboxGroup'
import { DetailedModal } from 'design-system/DetailedModal/DetailedModal'
import { Separator } from 'design-system/Separator/Separator'
import { useForm } from 'react-hook-form'
import { DatePicker } from 'ui-kit/form/DatePicker/DatePicker'

import fullRefreshIcon from '@/icons/full-refresh.svg'

import style from './IndividualOffersFilters.module.scss'
import { validationSchema } from './validationSchema'

type IndividualOffersFiltersProps = {
  isThing: boolean
  onClose: (filers?: FormFilters) => void
  initialFilters?: FormFilters
}

export type FormFiltersAsRecord = Record<
  keyof FormFilters,
  boolean | undefined | string
>
export type FormFilters = {
  physical: boolean
  digital: boolean
  manual: boolean
  synchronized: boolean
  startDate?: string
  endDate?: string
}

export const DEFAULT_SEARCH_FILTERS: FormFilters = {
  physical: false,
  digital: false,
  manual: false,
  synchronized: false,
  startDate: undefined,
  endDate: undefined,
}

export const DEFAULT_SEARCH_FILTERS_AS_RECORD: FormFiltersAsRecord =
  DEFAULT_SEARCH_FILTERS as FormFiltersAsRecord

export const IndividualOffersFilters = ({
  isThing,
  onClose,
  initialFilters,
}: Readonly<IndividualOffersFiltersProps>): JSX.Element => {
  const methods = useForm({
    resolver: zodResolver(validationSchema),
    defaultValues: DEFAULT_SEARCH_FILTERS,
    values: initialFilters,
    resetOptions: {
      keepDefaultValues: true,
    },
    mode: 'onChange',
  })

  return (
    <DetailedModal
      isOpen={true}
      onClose={() => onClose()}
      title={`Filtrer vos offres ${isThing ? 'de biens' : 'd’événements'}`}
      primaryAction={
        <Button
          label="Appliquer les filtres"
          color={ButtonColor.BRAND}
          variant={ButtonVariant.PRIMARY}
          disabled={!methods.formState.isValid}
          onClick={() => {
            // Parsing to transform iso strings to Dates
            onClose(methods.getValues())
          }}
        />
      }
      tertiaryAction={
        <Button
          label="Réinitialiser les filtres"
          color={ButtonColor.NEUTRAL}
          variant={ButtonVariant.TERTIARY}
          icon={fullRefreshIcon}
          disabled={!methods.formState.isDirty}
          onClick={() => {
            onClose(DEFAULT_SEARCH_FILTERS)
          }}
        />
      }
      isFooterFixed={true}
    >
      <form>
        <FormLayout>
          <FormLayout.Row>
            <CheckboxGroup
              label="Types d'offres"
              options={[
                {
                  label: 'Physiques',
                  checked: methods.watch('physical'),
                  onChange: (e) =>
                    methods.setValue('physical', e.target.checked, {
                      shouldDirty: true,
                    }),
                },
                {
                  label: 'Numériques',
                  checked: methods.watch('digital'),
                  onChange: (e) =>
                    methods.setValue('digital', e.target.checked, {
                      shouldDirty: true,
                    }),
                },
              ]}
            />
          </FormLayout.Row>
          <Separator className={style['seperator']} />
          <FormLayout.Row>
            <CheckboxGroup
              label="Mode de création"
              options={[
                {
                  label: 'Manuel',
                  checked: methods.watch('manual'),
                  onChange: (e) =>
                    methods.setValue('manual', e.target.checked, {
                      shouldDirty: true,
                    }),
                },
                {
                  label: 'Synchronisé',
                  checked: methods.watch('synchronized'),
                  onChange: (e) =>
                    methods.setValue('synchronized', e.target.checked, {
                      shouldDirty: true,
                    }),
                },
              ]}
            />
          </FormLayout.Row>

          {!isThing && (
            <>
              <Separator className={style['seperator']} />
              <FormLayout.Row inline>
                <DatePicker
                  {...methods.register('startDate')}
                  label={'Date de début'}
                  maxDate={
                    methods.watch('endDate')
                      ? new Date(methods.watch('endDate') ?? '')
                      : undefined
                  }
                  error={methods.formState.errors.startDate?.message}
                />
                <DatePicker
                  {...methods.register('endDate')}
                  label={'Date de fin'}
                  minDate={
                    methods.watch('startDate')
                      ? new Date(methods.watch('startDate') ?? '')
                      : undefined
                  }
                  error={methods.formState.errors.endDate?.message}
                />
              </FormLayout.Row>
            </>
          )}
        </FormLayout>
      </form>
    </DetailedModal>
  )
}
