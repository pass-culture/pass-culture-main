import { getIndividualOfferFactory } from '@/commons/utils/factories/individualApiFactories'

import {
  isOfferAllocineSynchronized,
  isOfferSynchronized,
} from '../offerSynchroStatus'

describe('offerSynchroStatus', () => {
  describe('isOfferSynchronized', () => {
    it('should return true when lastProvider exists', () => {
      const offer = getIndividualOfferFactory({
        lastProvider: { name: 'SomeProvider' },
      })

      expect(isOfferSynchronized(offer)).toBe(true)
    })

    it('should return false when lastProvider is null', () => {
      const offer = getIndividualOfferFactory({
        lastProvider: null,
      })

      expect(isOfferSynchronized(offer)).toBe(false)
    })

    it('should return false when lastProvider is ommitted', () => {
      const offer = getIndividualOfferFactory()

      expect(isOfferSynchronized(offer)).toBe(false)
    })
  })

  describe('isOfferSynchronizedViaAllocine', () => {
    it('should return true if last provider name is Allociné', () => {
      expect(
        isOfferAllocineSynchronized(
          getIndividualOfferFactory({
            lastProvider: {
              name: 'Allociné',
            },
          })
        )
      ).toBe(true)
    })

    it('should return false if last provider name does not contain Allociné', () => {
      expect(
        isOfferAllocineSynchronized(
          getIndividualOfferFactory({
            lastProvider: {
              name: 'Anyotherprovider',
            },
          })
        )
      ).toBe(false)
    })

    it('should return false if last provider is null', () => {
      expect(
        isOfferAllocineSynchronized(
          getIndividualOfferFactory({
            lastProvider: null,
          })
        )
      ).toBe(false)
    })

    it('should return false if last provider is undefined', () => {
      expect(
        isOfferAllocineSynchronized(
          getIndividualOfferFactory({ lastProvider: undefined })
        )
      ).toBe(false)
    })
  })
})
