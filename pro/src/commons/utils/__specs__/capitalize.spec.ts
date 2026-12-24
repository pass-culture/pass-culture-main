import { capitalize } from '@/commons/utils/capitalize'

describe('capitalize', () => {
  it('should capitalize the first letter of the string when the string is in lowercase', () => {
    expect(capitalize('hello')).toEqual('Hello')
    expect(capitalize('HELLO')).toEqual('HELLO')
    expect(capitalize('hello world')).toEqual('Hello world')
    expect(capitalize('HELLO WORLD')).toEqual('HELLO WORLD')
    expect(capitalize('hello world')).toEqual('Hello world')
    expect(capitalize('')).toEqual('')
  })
})
