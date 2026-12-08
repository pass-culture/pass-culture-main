import { api } from '@/apiClient/api'
import type {
  EducationalInstitutionResponseModel,
  EducationalInstitutionsResponseModel,
} from '@/apiClient/v1'

const MAX_ATTEMPTS_PER_PAGE = 3

// Retry each page independently, so that a single transient failure
// does not make the whole (~12 pages) aggregation fail.
const fetchPageWithRetry = async (
  page: number,
  attempt = 1
): Promise<EducationalInstitutionsResponseModel> => {
  try {
    return await api.getEducationalInstitutions({ query: { page } })
  } catch (error) {
    if (attempt >= MAX_ATTEMPTS_PER_PAGE) {
      throw error
    }
    return fetchPageWithRetry(page, attempt + 1)
  }
}

export const getEducationalInstitutions = async (): Promise<
  EducationalInstitutionResponseModel[]
> => {
  const firstPageResponse = await fetchPageWithRetry(1)

  const otherPagesResponses = await Promise.all(
    Array.from({ length: firstPageResponse.pages - 1 }, (_, index) =>
      fetchPageWithRetry(index + 2)
    )
  )

  return [firstPageResponse, ...otherPagesResponses].flatMap(
    (response) => response.educationalInstitutions
  )
}
