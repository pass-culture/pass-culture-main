import { useCallback, useEffect, useRef, useState } from 'react'
import { useDebouncedCallback } from 'use-debounce'

import type { ApiOption, SelectOption } from '@/commons/custom_types/form'
import type { RequiredIndicator } from '@/design-system/common/types'
import { SelectAutocomplete } from '@/ui-kit/form/SelectAutoComplete/SelectAutocomplete'

const DEBOUNCE_TIME_BEFORE_REQUEST = 400

export type ApiSelectProps<T extends ApiOption> = Readonly<{
  name: string
  label: string | JSX.Element
  disabled?: boolean
  className?: string
  description?: string
  error?: string
  required?: boolean
  minSearchLength?: number
  onSelect(option: T | undefined): void
  onCreate?(value: string): void
  onReset(): void
  searchApi: (searchText: string) => Promise<T[]>
  onSearchError?(): void
  searchInOptions?: (options: SelectOption[], pattern: string) => SelectOption[]
  value?: string
  thumbPlaceholder?: string
  requiredIndicator?: RequiredIndicator
}>

export function ApiSelect<T extends ApiOption>({
  name,
  label,
  disabled = false,
  className,
  description,
  error,
  required = true,
  minSearchLength = 3,
  onSelect,
  onCreate,
  onReset,
  searchApi,
  onSearchError,
  searchInOptions,
  value: currentValue,
  thumbPlaceholder,
  requiredIndicator,
}: ApiSelectProps<T>) {
  const [options, setOptions] = useState<SelectOption[]>([])
  const [value, setValue] = useState<string>(currentValue ?? '')
  const optionsMap = useRef<Map<string, T>>(new Map())
  const selectedLabel = useRef<{ value: string; label: string } | undefined>(
    undefined
  )
  const searchVersion = useRef(0)

  const fetchOptions = useCallback(
    async (searchText: string, version: number) => {
      if (searchText.trim().length < minSearchLength) {
        if (version === searchVersion.current) {
          optionsMap.current = new Map()
          setOptions([])
        }
        return
      }

      try {
        const data = await searchApi(searchText)
        if (version !== searchVersion.current) {
          return
        }
        const currentOption = data.find(
          (option) => option.value === currentValue
        )
        if (currentOption) {
          selectedLabel.current = {
            value: currentOption.value,
            label: currentOption.label,
          }
        }
        optionsMap.current = new Map(data.map((opt) => [opt.value, opt]))

        setOptions(
          data.map(({ value, label, description, thumbUrl }) => ({
            value,
            label,
            description,
            thumbUrl,
          }))
        )
      } catch {
        if (version === searchVersion.current) {
          optionsMap.current = new Map()
          setOptions([])
          onSearchError?.()
        }
      }
    },
    [currentValue, minSearchLength, onSearchError, searchApi]
  )

  const debouncedOnSearch = useDebouncedCallback(
    (searchText: string, version: number) => {
      void fetchOptions(searchText, version)
    },
    DEBOUNCE_TIME_BEFORE_REQUEST
  )

  // biome-ignore lint/correctness/useExhaustiveDependencies: only run on mount
  useEffect(() => {
    value && !disabled && void fetchOptions(value, searchVersion.current)
  }, [])

  useEffect(() => {
    setValue(currentValue ?? '')
  }, [currentValue])

  const creatableOption = value.length >= minSearchLength ? value : undefined

  return (
    <SelectAutocomplete
      name={name}
      label={label}
      options={options}
      searchInOptions={searchInOptions}
      thumbPlaceholder={thumbPlaceholder}
      description={description}
      onSearch={(searchText) => {
        const version = ++searchVersion.current
        optionsMap.current = new Map()
        setOptions([])
        if (searchText === '') {
          onReset()
        }
        setValue(searchText)
        debouncedOnSearch(searchText, version)
      }}
      onChange={(event) => {
        const selectedOption = optionsMap.current.get(event.target.value)
        if (selectedOption) {
          ++searchVersion.current
          selectedLabel.current = {
            value: selectedOption.value,
            label: selectedOption.label,
          }
          setValue(selectedOption.label)
          onSelect(selectedOption)
        } else {
          onCreate?.(event.target.value)
        }
      }}
      onBlur={() => {
        const previousSelection = selectedLabel.current
        setValue(
          previousSelection && previousSelection.value === currentValue
            ? previousSelection.label
            : (currentValue ?? '')
        )
        debouncedOnSearch(currentValue ?? '', ++searchVersion.current)
      }}
      creatableOption={onCreate && creatableOption}
      disabled={disabled}
      className={className}
      error={error}
      required={required}
      requiredIndicator={requiredIndicator}
      value={value}
    />
  )
}
