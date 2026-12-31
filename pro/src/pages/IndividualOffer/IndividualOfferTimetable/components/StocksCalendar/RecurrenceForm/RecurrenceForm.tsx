import { yupResolver } from '@hookform/resolvers/yup'
import { format } from 'date-fns'
import { useRef } from 'react'
import {
  FormProvider,
  useFieldArray,
  useForm,
  useFormContext,
} from 'react-hook-form'

import type { PriceCategoryResponseModelV2 } from '@/apiClient/v1'
import { useAnalytics } from '@/app/App/analytics/firebase'
import { Events } from '@/commons/core/FirebaseEvents/constants'
import type { SelectOption } from '@/commons/custom_types/form'
import { useIsCaledonian } from '@/commons/hooks/useIsCaledonian'
import {
  FORMAT_ISO_DATE_ONLY,
  isDateValid,
  mapDayToFrench,
} from '@/commons/utils/date'
import { formatLocalTimeDateString } from '@/commons/utils/timezone'
import { FormLayout } from '@/components/FormLayout/FormLayout'
import { MandatoryInfo } from '@/components/FormLayout/FormLayoutMandatoryInfo'
import { Button } from '@/design-system/Button/Button'
import { ButtonColor, ButtonVariant } from '@/design-system/Button/types'
import { RadioButtonGroup } from '@/design-system/RadioButtonGroup/RadioButtonGroup'
import { TextInput } from '@/design-system/TextInput/TextInput'
import fullClearIcon from '@/icons/full-clear.svg'
import fullErrorIcon from '@/icons/full-error.svg'
import fullMoreIcon from '@/icons/full-more.svg'
import { getPriceCategoryOptions } from '@/pages/IndividualOffer/commons/getPriceCategoryOptions'
import { DatePicker } from '@/ui-kit/form/DatePicker/DatePicker'
import { DayCheckbox } from '@/ui-kit/form/DayCheckbox/DayCheckbox'
import { Select } from '@/ui-kit/form/Select/Select'
import { TimePicker } from '@/ui-kit/form/TimePicker/TimePicker'
import { SvgIcon } from '@/ui-kit/SvgIcon/SvgIcon'
import { Tooltip } from '@/ui-kit/Tooltip/Tooltip'

import { QuantityPerPriceCategory } from '../../QuantityPerPriceCategory/QuantityPerPriceCategory'
import { computeInitialValues } from '../form/computeInitialValues'
import { isLastWeekOfMonth } from '../form/recurrenceUtils'
import {
  MonthlyOption,
  RecurrenceDays,
  type RecurrenceFormValues,
  RecurrenceType,
} from '../form/types'
import { getValidationSchema } from '../form/validationSchema'
import styles from './RecurrenceForm.module.scss'

export const RECURRENCE_FORM_ID = 'recurrence-form'

export interface RecurrenceFormProps {
  priceCategories: PriceCategoryResponseModelV2[]
  handleSubmit: (values: RecurrenceFormValues) => Promise<void>
}

const mapNumberToFrenchOrdinals = (n: number): string => {
  switch (n) {
    case 0:
      return 'premier'
    case 1:
      return 'deuxième'
    case 2:
      return 'troisième'
    case 3:
      return 'quatrième'
    case 4:
      return 'cinquième'
    default:
      throw new Error("A month couldn't have more than 5 weeks")
  }
}

const getMonthlyOptions = (values: RecurrenceFormValues) => {
  const startingDate = values.startingDate
    ? new Date(values.startingDate)
    : new Date()
  const xOfMonth = isDateValid(startingDate) ? startingDate.getDate() : 1

  const weekOfMonth = isDateValid(startingDate)
    ? Math.floor((startingDate.getDate() - 1) / 7)
    : 0

  const isLastDayOfMonth = isLastWeekOfMonth(startingDate)

  const dayName = isDateValid(values.startingDate)
    ? formatLocalTimeDateString(
        new Date(values.startingDate),
        undefined,
        'eeeeeeee'
      ).replace('.', '')
    : ''

  const options = [
    {
      label: `Tous les ${xOfMonth} du mois`,
      value: MonthlyOption.X_OF_MONTH,
    },
    {
      label: `Le ${mapNumberToFrenchOrdinals(weekOfMonth)} ${dayName} du mois`,
      value: MonthlyOption.BY_FIRST_DAY,
    },
  ]
  if (isLastDayOfMonth) {
    options.push({
      label: `Le dernier ${dayName} du mois`,
      value: MonthlyOption.BY_LAST_DAY,
    })
  }

  return options
}

const BeginningTimesForm = (): JSX.Element => {
  const { register, watch, formState } = useFormContext<RecurrenceFormValues>()
  const startingDate = watch('startingDate')
  const now = new Date()
  const suggestedTimeList =
    startingDate?.split('T')[0] === format(now, FORMAT_ISO_DATE_ONLY)
      ? {
          min: `${format(now, 'HH')}:${String(now.getMinutes() + 1).padStart(2, '0')}`,
        }
      : undefined

  const { fields, append, remove } = useFieldArray({
    name: 'beginningTimes',
  })
  const addTimeBtnRef = useRef<HTMLButtonElement>(null)

  const onRemoveTime = (index: number) => {
    addTimeBtnRef.current?.focus()
    remove(index)
  }

  return (
    <fieldset>
      <legend className={styles['visually-hidden']}>
        Horaires pour l’ensemble de ces dates
      </legend>
      <div className={styles['section']}>
        <h3 className={styles['legend']}>
          Horaires pour l'ensemble de ces dates
        </h3>

        <FormLayout.Row>
          <div className={styles['beginning-time-list']}>
            {fields.map((field, index) => (
              <div key={field.id} className={styles['time-slot']}>
                <TimePicker
                  label={`Horaire ${index + 1}`}
                  className={styles['time-slot-picker']}
                  suggestedTimeList={suggestedTimeList}
                  error={
                    formState.errors.beginningTimes?.[index]?.beginningTime
                      ?.message
                  }
                  {...register(`beginningTimes.${index}.beginningTime`)}
                  required
                />
                {watch('beginningTimes').length > 1 && (
                  <div className={styles['time-slot-clear']}>
                    <Tooltip content={`Supprimer l'horaire ${index + 1}`}>
                      <button
                        type="button"
                        className={styles['time-slot-clear-button']}
                        onClick={() => onRemoveTime(index)}
                      >
                        <SvgIcon
                          alt={`Supprimer l'horaire ${index + 1}`}
                          src={fullClearIcon}
                          className={styles['time-slot-clear-button-icon']}
                        ></SvgIcon>
                      </button>
                    </Tooltip>
                  </div>
                )}
              </div>
            ))}
          </div>
          <Button
            ref={addTimeBtnRef}
            variant={ButtonVariant.TERTIARY}
            color={ButtonColor.NEUTRAL}
            icon={fullMoreIcon}
            onClick={() => {
              append('')
              const inputToFocus = `beginningTimes.${watch('beginningTimes').length}`

              // The input we want to focus has not been rendered yet
              setTimeout(() => {
                document.getElementById(inputToFocus)?.focus()
              }, 0)
            }}
            label="Ajouter un créneau"
          />
        </FormLayout.Row>
      </div>
    </fieldset>
  )
}

const PriceCategoriesForm = ({
  priceCategoryOptions,
}: {
  priceCategoryOptions: SelectOption<number>[]
}): JSX.Element => {
  return (
    <fieldset>
      <legend className={styles['visually-hidden']}>
        Places et tarifs par horaire
      </legend>
      <div className={styles['section']}>
        <h3 className={styles['legend']}>Places et tarifs par horaire</h3>
        <QuantityPerPriceCategory priceCategoryOptions={priceCategoryOptions} />
      </div>
    </fieldset>
  )
}

export const RecurrenceForm = ({
  priceCategories,
  handleSubmit,
}: RecurrenceFormProps): JSX.Element => {
  const { logEvent } = useAnalytics()
  const isCaledonian = useIsCaledonian()

  const priceCategoryOptions = getPriceCategoryOptions(
    priceCategories,
    isCaledonian
  )

  const methods = useForm<RecurrenceFormValues>({
    defaultValues: computeInitialValues(priceCategoryOptions),
    resolver: yupResolver<RecurrenceFormValues, unknown, unknown>(
      getValidationSchema()
    ),
    mode: 'onTouched',
  })

  const monthlyOptions = getMonthlyOptions(methods.watch())

  const onRecurrenceTypeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    methods.setValue('recurrenceType', e.target.value as RecurrenceType)
    methods.setValue('startingDate', '')
    methods.setValue('endingDate', '')
  }
  const startingDateRegistration = methods.register('startingDate', {
    onChange: () => {
      methods
        .getValues('beginningTimes')
        .forEach(({ beginningTime }, index) => {
          if (beginningTime) {
            void methods.trigger(`beginningTimes.${index}.beginningTime`)
          }
        })
    },
  })
  const startingDate = methods.watch('startingDate')
  const recurrenceType = methods.watch('recurrenceType')
  const minDateForEndingDate = isDateValid(startingDate)
    ? new Date(startingDate)
    : new Date()

  return (
    <FormProvider {...methods}>
      <form
        id={RECURRENCE_FORM_ID}
        onSubmit={(e) => {
          e.stopPropagation()
          e.preventDefault()
          return methods.handleSubmit(handleSubmit)(e)
        }}
        className={styles['form']}
        noValidate
      >
        <div className={styles['form-content']}>
          <MandatoryInfo />
          <div className={styles['recurrence-section']}>
            <RadioButtonGroup
              label={
                <h3 className={styles['radio-group-title']}>
                  Cet évènement aura lieu
                </h3>
              }
              display="horizontal"
              options={[
                { label: 'Une seule fois', value: RecurrenceType.UNIQUE },
                { label: 'Tous les jours', value: RecurrenceType.DAILY },
                { label: 'Toutes les semaines', value: RecurrenceType.WEEKLY },
                { label: 'Tous les mois', value: RecurrenceType.MONTHLY },
              ]}
              variant="detailed"
              sizing="hug"
              name="recurrenceType"
              checkedOption={recurrenceType}
              onChange={onRecurrenceTypeChange}
            />
          </div>
          <fieldset>
            <legend className={styles['visually-hidden']}>
              Choix des dates de l'évènement
            </legend>
            <div className={styles['section']}>
              {recurrenceType === RecurrenceType.WEEKLY && (
                <>
                  <div className={styles['day-inputs']}>
                    {Object.values(RecurrenceDays).map((day) => {
                      const frenchDay = mapDayToFrench(day)
                      return (
                        <DayCheckbox
                          key={day}
                          name={day}
                          label={frenchDay[0]}
                          tooltipContent={frenchDay}
                          checked={methods.watch('days').includes(day)}
                          onChange={(e) => {
                            const newDays = new Set(methods.watch('days'))
                            if (e.target.checked) {
                              newDays.add(day)
                            } else {
                              newDays.delete(day)
                            }
                            methods.setValue('days', Array.from(newDays))
                          }}
                        />
                      )
                    })}
                  </div>
                  {methods.formState.errors.days && (
                    <p role="alert" className={styles['days-error']}>
                      <SvgIcon src={fullErrorIcon} alt="" width="16" />
                      <span data-testid={`error-days`}>
                        {methods.formState.errors.days.message}
                      </span>
                    </p>
                  )}
                </>
              )}
              {recurrenceType !== RecurrenceType.MONTHLY && (
                <FormLayout.Row inline>
                  <DatePicker
                    label={
                      recurrenceType === RecurrenceType.UNIQUE
                        ? 'Date de l’évènement'
                        : 'Du'
                    }
                    className={styles['date-input']}
                    minDate={new Date()}
                    error={methods.formState.errors.startingDate?.message}
                    required
                    {...startingDateRegistration}
                  />

                  {recurrenceType !== RecurrenceType.UNIQUE && (
                    <DatePicker
                      label="Au"
                      className={styles['date-input']}
                      minDate={minDateForEndingDate}
                      error={methods.formState.errors.endingDate?.message}
                      required
                      {...methods.register('endingDate')}
                    />
                  )}
                </FormLayout.Row>
              )}

              {recurrenceType === RecurrenceType.MONTHLY && (
                <FormLayout.Row inline>
                  <DatePicker
                    label={'Premier évènement le'}
                    className={styles['date-input']}
                    minDate={new Date()}
                    error={methods.formState.errors.startingDate?.message}
                    required
                    {...startingDateRegistration}
                  />

                  <Select
                    label="Détail de la récurrence"
                    options={monthlyOptions}
                    className={styles['monthly-option-input']}
                    defaultOption={{
                      label: 'Sélectionner une option',
                      value: '',
                    }}
                    required
                    error={methods.formState.errors.monthlyOption?.message}
                    {...methods.register('monthlyOption')}
                  />

                  <DatePicker
                    label="Fin de la récurrence"
                    className={styles['date-input']}
                    minDate={minDateForEndingDate}
                    error={methods.formState.errors.endingDate?.message}
                    required
                    {...methods.register('endingDate')}
                  />
                </FormLayout.Row>
              )}
            </div>
          </fieldset>
          <BeginningTimesForm />
          <PriceCategoriesForm priceCategoryOptions={priceCategoryOptions} />
          <fieldset>
            <legend className={styles['visually-hidden']}>
              Date limite de réservation
            </legend>
            <div className={styles['section']} data-last-section>
              <h3 className={styles['legend']}>Date limite de réservation</h3>
              <div className={styles['booking-date-limit-input']}>
                <TextInput
                  label="Nombre de jours avant le début de l’évènement"
                  type="number"
                  step={1}
                  min={0}
                  error={
                    methods.formState.errors.bookingLimitDateInterval?.message
                  }
                  {...methods.register('bookingLimitDateInterval')}
                  onBlur={() => {
                    const bookingLimitDateInterval = methods.watch(
                      'bookingLimitDateInterval'
                    )
                    if (bookingLimitDateInterval) {
                      logEvent(Events.UPDATED_BOOKING_LIMIT_DATE, {
                        bookingLimitDateInterval: bookingLimitDateInterval,
                      })
                    }
                  }}
                />
              </div>
            </div>
          </fieldset>
        </div>
      </form>
    </FormProvider>
  )
}
