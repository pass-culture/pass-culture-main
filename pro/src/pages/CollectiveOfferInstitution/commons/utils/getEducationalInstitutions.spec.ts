import { api } from '@/apiClient/api'
import type { EducationalInstitutionsResponseModel } from '@/apiClient/v1'

import { getEducationalInstitutions } from './getEducationalInstitutions'

describe('getEducationalInstitutions', () => {
  let institutionsPaginated: EducationalInstitutionsResponseModel
  beforeEach(() => {
    institutionsPaginated = {
      pages: 3,
      page: 1,
      total: 9,
      educationalInstitutions: [
        {
          id: 12,
          name: 'Institution 1',
          postalCode: '91190',
          city: 'Gif-sur-Yvette',
          phoneNumber: '',
          institutionId: 'ABCDED11',
          institutionType: 'Collège',
        },
        {
          id: 24,
          name: 'Institution 2',
          postalCode: '75005',
          city: 'Paris',
          phoneNumber: '',
          institutionId: 'ABCDED12',
          institutionType: 'Collège',
        },
        {
          id: 42,
          name: 'Institution 3',
          postalCode: '33000',
          city: 'Bordeaux',
          phoneNumber: '',
          institutionId: 'ABCDED13',
          institutionType: 'Collège',
        },
      ],
    }
  })

  it('should return an error when the institutions could not be retrieved', async () => {
    vi.spyOn(api, 'getEducationalInstitutions').mockRejectedValue(
      new Error('no institution found')
    )

    await expect(() => getEducationalInstitutions()).rejects.toThrow()
    expect(api.getEducationalInstitutions).toHaveBeenCalledTimes(3)
  })

  it('should return an error if any page keeps returning an error', async () => {
    vi.spyOn(api, 'getEducationalInstitutions').mockImplementation((options) =>
      options?.query?.page === 3
        ? Promise.reject(new Error('no institution found'))
        : Promise.resolve({
            ...institutionsPaginated,
            page: options?.query?.page ?? 1,
          })
    )

    await expect(() => getEducationalInstitutions()).rejects.toThrow()
  })

  it('should retry a page that failed transiently', async () => {
    vi.spyOn(api, 'getEducationalInstitutions')
      .mockResolvedValueOnce(institutionsPaginated)
      .mockResolvedValueOnce({ ...institutionsPaginated, page: 2 })
      .mockRejectedValueOnce(new Error('timeout'))
      .mockResolvedValueOnce({ ...institutionsPaginated, page: 3 })

    const response = await getEducationalInstitutions()

    expect(response).toHaveLength(9)
    expect(api.getEducationalInstitutions).toHaveBeenCalledTimes(4)
  })

  it('should return a confirmation when all results are retrieved', async () => {
    vi.spyOn(api, 'getEducationalInstitutions')
      .mockResolvedValueOnce(institutionsPaginated)
      .mockResolvedValueOnce({ ...institutionsPaginated, page: 2 })
      .mockResolvedValueOnce({ ...institutionsPaginated, page: 3 })
    const response = await getEducationalInstitutions()
    expect(response).toHaveLength(9)
  })
})
