/**
 * Capitalize the first letter of the string
 * @param [first, ...rest] - The first letter of the string to capitalize and the rest of the string
 * @returns The string with the first letter capitalized
 */
export const capitalize = ([first, ...rest]: string) =>
  first ? first.toUpperCase() + rest.join('') : ''
