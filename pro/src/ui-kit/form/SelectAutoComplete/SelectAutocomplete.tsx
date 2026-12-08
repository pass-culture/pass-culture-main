import classNames from 'classnames'
import fullErrorIcon from 'icons/full-error.svg'
import {
  type ForwardedRef,
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from 'react'

import type { SelectOption } from '@/commons/custom_types/form'
import { noop } from '@/commons/utils/noop'
import { FieldHeader } from '@/design-system/common/FieldHeader/FieldHeader'
import type { RequiredIndicator } from '@/design-system/common/types'
import { SvgIcon } from '@/ui-kit/SvgIcon/SvgIcon'

import { OptionsList } from './OptionsList/OptionsList'
import styles from './SelectAutocomplete.module.scss'
import { Toggle } from './Toggle/Toggle'

export type CustomEvent<T extends 'change' | 'blur'> = {
  type: T
  target: { name: string; value: string }
}

/**
 * Base props for the SelectAutocomplete component
 */
export type SelectAutocompleteProps = {
  /** Name of the field, used for form submission and accessibility */
  name: string
  /** Label displayed above the input */
  label: string | JSX.Element
  /** List of available options */
  options: SelectOption[]
  /** Placeholder for the options thumbnails*/
  thumbPlaceholder?: string
  /** Helper text displayed below the input */
  description?: string
  /** Disables the input and prevents interaction */
  disabled?: boolean
  /** Indicates if the field is required */
  required?: boolean
  /** What type of required indicator is displayed */
  requiredIndicator?: RequiredIndicator
  /** Additional CSS class names */
  className?: string
  /** Error message to display */
  error?: string
  /** Called when the selected value changes */
  onChange?(e: CustomEvent<'change'>): void
  /** Called when the input loses focus */
  onBlur?(e: CustomEvent<'blur'>): void
  /** Value of the input */
  value?: string
  /** Called when the search input changes */
  onSearch?(pattern: string): void
  /** Custom function to filter options based on search pattern */
  searchInOptions?(options: SelectOption[], pattern: string): SelectOption[]
  /** Called when the dropdown opens */
  shouldResetOnOpen?: boolean
  /** Clear the search text when the input loses focus */
  clearSearchOnBlur?: boolean
  /** Value of the creatable option */
  creatableOption?: string
}

const defaultSearchInOptions = (options: SelectOption[], pattern: string) =>
  options.filter((opt) =>
    opt.label.toLowerCase().includes(pattern.trim().toLowerCase())
  )

export const SelectAutocomplete = forwardRef(
  (
    {
      className,
      disabled = false,
      name,
      required = true,
      requiredIndicator = 'symbol',
      label,
      options,
      thumbPlaceholder,
      description,
      error,
      onChange = () => noop,
      onBlur = () => noop,
      value,
      onSearch = () => noop,
      searchInOptions = defaultSearchInOptions,
      creatableOption,
      shouldResetOnOpen = false,
      clearSearchOnBlur = false,
    }: SelectAutocompleteProps,
    ref: ForwardedRef<HTMLInputElement>
  ): JSX.Element => {
    const [searchField, setSearchField] = useState('') // Represents the <input type="search"> value while typing (e.g. "Alpes de Ha…")
    const [isDropdownOpen, setIsDropdownOpen] = useState(false)
    const [hoveredOptionIndex, setHoveredOptionIndex] = useState<number | null>(
      null
    ) // Represents the index of the hovered option while using keyboard (for a11y), useful for the "aria-activedescendant" attribute

    const optionsLabelByValue = useRef<Map<string, string>>(undefined) // Hashtables for the options (ex: "05" -> "Hautes-Alpes")
    const optionsValueByLabel = useRef<Map<string, string>>(undefined) // Inverted hashtables for the labels (ex: "Hautes-Alpes" -> "05")
    const containerRef = useRef<HTMLDivElement>(null)
    const inputRef = useRef<HTMLInputElement>(null) // Ref for "searchField"
    const listRef = useRef<HTMLUListElement>(null) // Ref for <ul> dropdown

    useEffect(() => {
      optionsLabelByValue.current = new Map(
        options.map(({ label, value }) => [value as string, label])
      )
      optionsValueByLabel.current = new Map(
        options.map(({ label, value }) => [label, value as string])
      )
    }, [options])

    const handleClickOutside = useCallback((e: MouseEvent): void => {
      if (!containerRef.current?.contains(e.target as Node)) {
        setIsDropdownOpen(false)
      }
    }, [])

    useEffect(() => {
      if (containerRef.current) {
        document.addEventListener('mousedown', handleClickOutside)
      }

      return () => {
        document.removeEventListener('mousedown', handleClickOutside)
      }
    }, [handleClickOutside])

    // Memoized because `options` can be very large (e.g. ~12k educational institutions)
    // and this component re-renders on every hover/keyboard navigation.
    // Pass a stable `searchInOptions` reference to benefit from it.
    const filteredOptions = useMemo(
      () => searchInOptions(options, searchField),
      [searchInOptions, options, searchField]
    )

    const optionsListSize = filteredOptions.length + (creatableOption ? 1 : 0)

    const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
      switch (event.key) {
        case 'ArrowUp':
          if (hoveredOptionIndex !== null) {
            event.preventDefault()

            const newIndex =
              (hoveredOptionIndex - 1 + optionsListSize) % optionsListSize

            setHoveredOptionIndex(newIndex)
            const nextHoveredElement =
              listRef.current?.getElementsByTagName('li')[newIndex]
            nextHoveredElement?.scrollIntoView({ block: 'nearest' })
          }
          break
        case 'ArrowDown':
          openDropdown()
          if (hoveredOptionIndex === null) {
            if (optionsListSize > 0) {
              setHoveredOptionIndex(0)
            }
          } else {
            const newIndex = (hoveredOptionIndex + 1) % optionsListSize

            setHoveredOptionIndex(newIndex)
            const nextHoveredElement =
              listRef.current?.getElementsByTagName('li')[newIndex]
            nextHoveredElement?.scrollIntoView({ block: 'nearest' })
          }
          break
        case 'Enter':
          if (isDropdownOpen && hoveredOptionIndex !== null) {
            event.preventDefault()
            if (creatableOption) {
              if (hoveredOptionIndex === 0) {
                createOption(creatableOption)
              } else {
                selectOption(filteredOptions[hoveredOptionIndex - 1])
              }
            } else {
              filteredOptions[hoveredOptionIndex] &&
                selectOption(filteredOptions[hoveredOptionIndex])
            }
          }
          break
        case 'Escape':
          event.preventDefault()
          if (isDropdownOpen) {
            setHoveredOptionIndex(null)
            setIsDropdownOpen(false)
          } else {
            setSearchField('')
          }
          break
        case 'Tab':
          setHoveredOptionIndex(null)
          setIsDropdownOpen(false)
          break
        default:
          break
      }
    }

    const selectOption = (option: SelectOption) => {
      setSearchField(option.label)

      onChange({
        type: 'change',
        target: { name, value: option.value },
      })

      setIsDropdownOpen(false)
      setHoveredOptionIndex(null)
    }

    const createOption = (creatableOption: string) => {
      onChange({
        type: 'change',
        target: { name, value: creatableOption },
      })

      setIsDropdownOpen(false)
      setHoveredOptionIndex(null)
    }

    const openDropdown = () => {
      if (!isDropdownOpen) {
        setIsDropdownOpen(true)
        if (shouldResetOnOpen) {
          setSearchField('')
          onSearch('')
        }
      }
    }

    const toggleDropdown = () => {
      setIsDropdownOpen(!isDropdownOpen)
      inputRef.current?.focus()
    }

    useEffect(() => {
      const externalValue = value ?? inputRef.current?.value ?? ''

      const externalLabel = optionsLabelByValue.current?.get(externalValue)

      setSearchField(externalLabel || externalValue)
    }, [value])

    useImperativeHandle(ref, () => inputRef.current as HTMLInputElement)

    return (
      <div>
        <FieldHeader
          fieldId={name}
          label={label}
          description={description}
          required={required}
          requiredIndicator={requiredIndicator}
        />

        <div
          className={classNames(
            styles['select-autocomplete-container'],
            className
          )}
          ref={containerRef}
        >
          {/* Search field */}
          <div
            className={classNames(
              styles['select-autocomplete-input-container']
            )}
          >
            <input
              {...(hoveredOptionIndex !== null && {
                'aria-activedescendant': `option-${name}-${hoveredOptionIndex}`,
              })}
              onClick={openDropdown}
              className={classNames(
                styles['select-autocomplete-placeholder-input'],
                {
                  [styles['has-error']]: Boolean(error),
                }
              )}
              onKeyDown={handleKeyDown}
              type="search"
              disabled={disabled}
              aria-invalid={Boolean(error)}
              aria-autocomplete="list"
              aria-controls={`list-${name}`}
              id={name}
              aria-expanded={isDropdownOpen}
              aria-haspopup="listbox"
              aria-required={required}
              role="combobox"
              value={searchField}
              ref={inputRef}
              name={name}
              autoComplete="off"
              onChange={(e) => {
                setHoveredOptionIndex(null)
                setSearchField(e.target.value)

                onSearch(e.target.value)

                openDropdown()
              }}
              onBlur={(e) => {
                setSearchField(clearSearchOnBlur ? '' : e.target.value)
                setHoveredOptionIndex(null)

                const value =
                  optionsValueByLabel.current?.get(e.target.value) ?? ''

                onBlur({
                  type: 'blur',
                  target: { name, value },
                })
              }}
            />
            <Toggle
              fieldName={name}
              disabled={disabled}
              isOpen={isDropdownOpen}
              toggleField={toggleDropdown}
            />
          </div>

          <div className={styles['field-overlay']}>
            {isDropdownOpen && (
              <OptionsList
                className={className}
                fieldName={name}
                filteredOptions={filteredOptions}
                setHoveredOptionIndex={setHoveredOptionIndex}
                listRef={listRef}
                hoveredOptionIndex={hoveredOptionIndex}
                selectOption={selectOption}
                createOption={createOption}
                thumbPlaceholder={thumbPlaceholder}
                creatableOption={creatableOption}
              />
            )}
          </div>
        </div>

        {error && (
          <p
            role="alert"
            id={`error-details-${name}`}
            className={styles['field-error']}
          >
            <SvgIcon
              src={fullErrorIcon}
              className={styles['field-error-icon']}
              alt=""
              width="16"
            />
            <span data-testid={`error-${name}`}>{error}</span>
          </p>
        )}
      </div>
    )
  }
)

SelectAutocomplete.displayName = 'SelectAutocomplete'
