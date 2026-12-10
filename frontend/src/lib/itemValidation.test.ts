import { describe, expect, test } from 'vitest'
import { ApiError } from '../api/client'
import {
  EMPTY_ITEM,
  FALLBACK_CATEGORIES,
  isValidImageUrl,
  isValidPrice,
  normalisePrice,
  serverItemErrors,
  toUpdateRequest,
  validateItem,
} from './itemValidation'

describe('Admin item validation (FR18, UC-12)', () => {
  test.each(['0', '0.00', '3', '3.5', '3.50', '99999999.99'])(
    'test_uc12_price_%s_is_accepted',
    (price) => expect(isValidPrice(price)).toBe(true),
  )

  test.each(['', '-1', '3.999', 'abc', '£3', '3,50', '1e3', '123456789'])(
    'test_uc12_price_%s_is_rejected',
    (price) => expect(isValidPrice(price)).toBe(false),
  )

  test('test_uc12_price_is_padded_without_float_arithmetic', () => {
    expect(normalisePrice('2.5')).toBe('2.50')
    expect(normalisePrice('3')).toBe('3.00')
    expect(normalisePrice('0.1')).toBe('0.10')
    expect(normalisePrice('12345678.99')).toBe('12345678.99')
  })

  test('test_uc12_image_url_forms', () => {
    expect(isValidImageUrl('https://example.com/a.jpg')).toBe(true)
    expect(isValidImageUrl('/images/a.jpg')).toBe(true)
    expect(isValidImageUrl('//evil.example/a.jpg')).toBe(false)
    expect(isValidImageUrl('javascript:alert(1)')).toBe(false)
    expect(isValidImageUrl('/images/a b.jpg')).toBe(false)
  })

  test('test_uc12_valid_item_has_no_errors', () => {
    const values = {
      ...EMPTY_ITEM,
      name: 'Scone',
      description: 'Fruit',
      price: '2.50',
      image_url: '/images/scone.jpg',
      category: 'cakes_pastries',
    }
    expect(validateItem(values, FALLBACK_CATEGORIES)).toEqual({})
  })

  test('test_uc12_category_must_be_one_of_the_options', () => {
    const errors = validateItem({ ...EMPTY_ITEM, category: 'hot_drinks' }, FALLBACK_CATEGORIES)
    expect(errors.category).toBe('Choose a category')
  })

  test('test_open_question_13_update_sends_only_changed_fields', () => {
    const original = {
      ...EMPTY_ITEM,
      name: 'Latte',
      description: 'Milky',
      price: '3.40',
      image_url: '/l.jpg',
      category: 'drinks',
    }
    expect(toUpdateRequest(original, { ...original })).toEqual({})
    expect(toUpdateRequest(original, { ...original, price: '3.4' })).toEqual({})
    expect(toUpdateRequest(original, { ...original, price: '3.75', is_available: false })).toEqual({
      price: '3.75',
      is_available: false,
    })
  })

  test('test_uc12_server_errors_map_to_fields', () => {
    expect(
      serverItemErrors(new ApiError(422, { code: 'invalid_menu_item', message: "The item's name is required." })),
    ).toEqual({ name: "The item's name is required." })
    expect(
      serverItemErrors(
        new ApiError(422, {
          code: 'invalid_menu_item',
          message: 'The image URL must start with https://, http:// or /.',
        }),
      ),
    ).toHaveProperty('image_url')
    expect(
      serverItemErrors(
        new ApiError(422, {
          code: 'validation_error',
          message: 'x',
          fields: [{ loc: ['body', 'category'], msg: 'bad' }],
        }),
      ),
    ).toEqual({ category: 'Choose a category' })
  })
})
