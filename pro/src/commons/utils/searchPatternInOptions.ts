import type { SelectOption } from '@/commons/custom_types/form'

import { normalizeStrForSearch } from './normalizeStrForSearch'

export type SelectOptionNormalized = SelectOption & {
  /** Precomputed `normalizeStrForSearch(label)`, avoids normalizing it on every search */
  normalizedLabel?: string
}

export const searchPatternInOptions = (
  options: SelectOptionNormalized[],
  pattern: string,
  maxDisplayedCount?: number
): SelectOptionNormalized[] => {
  const matchingOptions: SelectOptionNormalized[] = []
  const patternWords = normalizeStrForSearch(pattern || '').split(' ')

  for (const option of options) {
    //  Only search for matches while there are less matches found than max expected results
    if (maxDisplayedCount && matchingOptions.length >= maxDisplayedCount) {
      break
    }

    const normalizedOptionLabel =
      option.normalizedLabel ?? normalizeStrForSearch(option.label)

    //  Look for options containing all of the pattern words
    const isLabelMatchingPattern = patternWords.every((word) =>
      normalizedOptionLabel.includes(word)
    )

    if (isLabelMatchingPattern) {
      matchingOptions.push(option)
    }
  }

  return matchingOptions
}
