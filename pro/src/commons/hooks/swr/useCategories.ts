import useSWRImmutable from 'swr/immutable'

import { api } from '@/apiClient/api'
import { GET_CATEGORIES_QUERY_KEY } from '@/commons/config/swrQueryKeys'

const EMPTY_CATEGORIES = { categories: [], subcategories: [] }

// The categories only change with a backend deployment: no need to refetch them on each mount.
// No `fallbackData` here: with it, `swr/immutable` would consider the data as already loaded and never fetch.
export const useCategories = () => {
  const result = useSWRImmutable([GET_CATEGORIES_QUERY_KEY], () =>
    api.getCategories()
  )
  return { ...result, data: result.data ?? EMPTY_CATEGORIES }
}
