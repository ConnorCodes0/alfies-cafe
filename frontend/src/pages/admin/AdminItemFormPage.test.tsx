import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, test, vi } from 'vitest'
import { adminHandlers, adminItem, adminItemList, apiError, mockApi, renderAt } from '../../test/api'

function change(label: RegExp | string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

async function fillNewItem() {
  fireEvent.change(await screen.findByLabelText(/^Name/), { target: { value: ' Scone ' } })
  change(/^Description/, 'Fruit scone with jam')
  change(/^Price/, '2.5')
  change(/^Image URL/, '/images/scone.jpg')
  change(/^Category/, 'cakes_pastries')
}

afterEach(() => {
  vi.restoreAllMocks()
})

// --- Photo upload (FR18): the upload uses XMLHttpRequest (for progress), faked here ---

interface XhrReply {
  status: number
  body: unknown
}

class FakeXhr {
  static sent: FakeXhr[] = []
  static reply: XhrReply = { status: 200, body: adminItem() }
  method = ''
  url = ''
  headers: Record<string, string> = {}
  withCredentials = false
  status = 0
  responseText = ''
  body: FormData | null = null
  upload: { onprogress: ((event: ProgressEvent) => void) | null } = { onprogress: null }
  onload: (() => void) | null = null
  onerror: (() => void) | null = null

  open(method: string, url: string) {
    this.method = method
    this.url = url
  }

  setRequestHeader(name: string, value: string) {
    this.headers[name] = value
  }

  getResponseHeader() {
    return null
  }

  send(body: FormData) {
    this.body = body
    FakeXhr.sent.push(this)
    setTimeout(() => {
      this.upload.onprogress?.({ lengthComputable: true, loaded: 1, total: 2 } as ProgressEvent)
      this.status = FakeXhr.reply.status
      this.responseText = JSON.stringify(FakeXhr.reply.body)
      this.onload?.()
    }, 0)
  }
}

function useFakeUpload(reply: XhrReply = { status: 200, body: adminItem() }) {
  FakeXhr.sent = []
  FakeXhr.reply = reply
  vi.stubGlobal('XMLHttpRequest', FakeXhr)
  // jsdom has no object URLs; the preview only needs a string.
  Object.defineProperty(URL, 'createObjectURL', { value: vi.fn(() => 'blob:preview'), configurable: true })
  Object.defineProperty(URL, 'revokeObjectURL', { value: vi.fn(), configurable: true })
}

function photoFile(type = 'image/jpeg', size = 1024, name = 'IMG_0001.jpg') {
  return new File([new Uint8Array(size)], name, { type })
}

async function choosePhoto(file: File) {
  const input = await screen.findByLabelText(/^Upload a/)
  fireEvent.change(input, { target: { files: [file] } })
}

describe('Admin add/edit item form (FR18, UC-12, Open question 13, ui-design §7.3)', () => {
  test('test_uc12_add_item_sends_price_as_a_decimal_string', async () => {
    const api = mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'POST /api/admin/menu-items': { status: 201, body: adminItem({ item_id: 9, name: 'Scone' }) },
      }),
    )
    const { router } = renderAt('/admin/items/new')

    await fillNewItem()
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    expect(api.callsTo('POST /api/admin/menu-items')[0].body).toEqual({
      name: 'Scone',
      description: 'Fruit scone with jam',
      price: '2.50',
      image_url: '/images/scone.jpg',
      category: 'cakes_pastries',
      is_available: true,
    })
    expect(await screen.findByText('Saved')).toBeInTheDocument()
  })

  test('test_fr18_category_select_lists_the_api_categories', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin/items/new')

    const select = await screen.findByLabelText(/^Category/)
    const labels = Array.from((select as HTMLSelectElement).options).map((option) => option.text)
    expect(labels).toEqual([
      'Select…',
      'Breakfast',
      'Lunch',
      'Light bites',
      'Drinks',
      'Cakes & Pastries',
      'Merchandise',
    ])
  })

  test('test_fr18_category_select_falls_back_to_the_fixed_six', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: { items: [] } } }))
    renderAt('/admin/items/new')

    const select = (await screen.findByLabelText(/^Category/)) as HTMLSelectElement
    expect(select.options).toHaveLength(7)
  })

  test('test_uc12_invalid_fields_are_flagged_before_anything_is_sent', async () => {
    const api = mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin/items/new')

    fireEvent.change(await screen.findByLabelText(/^Price/), { target: { value: '3.999' } })
    change(/^Image URL/, 'ftp://x')
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(screen.getByText(/Enter a name/)).toBeInTheDocument()
    expect(screen.getByText('Enter a description')).toBeInTheDocument()
    expect(screen.getByText('Price must be 0 or more with up to 2 decimal places')).toBeInTheDocument()
    expect(screen.getByText(/Enter an image URL/)).toBeInTheDocument()
    expect(screen.getByText('Choose a category')).toBeInTheDocument()
    expect(screen.getByLabelText(/^Name/)).toHaveFocus()
    expect(screen.getByLabelText(/^Price/)).toHaveAttribute('aria-invalid', 'true')
    expect(api.callsTo('POST /api/admin/menu-items')).toHaveLength(0)
  })

  test('test_uc12_server_price_error_is_shown_on_the_price_field', async () => {
    mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'POST /api/admin/menu-items': apiError(
          422,
          'invalid_price',
          'Price must be a number of pounds and pence, zero or more (e.g. 3.50).',
        ),
      }),
    )
    renderAt('/admin/items/new')
    await fillNewItem()
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByText(/Price must be a number of pounds and pence/)).toBeInTheDocument()
    expect(screen.getByLabelText(/^Price/)).toHaveFocus()
  })

  test('test_fr18_edit_loads_the_item_and_patches_only_changed_fields', async () => {
    const api = mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'PATCH /api/admin/menu-items/1': { body: adminItem({ price: '4.25' }) },
      }),
    )
    const { router } = renderAt('/admin/items/1')

    const price = await screen.findByLabelText(/^Price/)
    expect(price).toHaveValue('4.00')
    expect(screen.getByLabelText(/^Name/)).toHaveValue('Porridge')
    expect(screen.getByLabelText(/^Category/)).toHaveValue('breakfast')

    fireEvent.change(price, { target: { value: '4.25' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    expect(api.callsTo('PATCH /api/admin/menu-items/1')[0].body).toEqual({ price: '4.25' })
  })

  test('test_fr18_edit_unknown_item_shows_no_longer_exists', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin/items/99')

    expect(await screen.findByRole('heading', { name: 'This item no longer exists' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to items' })).toHaveAttribute('href', '/admin')
  })

  test('test_fr18_cancel_with_unsaved_changes_asks_to_discard', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    const { router } = renderAt('/admin/items/1')

    fireEvent.change(await screen.findByLabelText(/^Name/), { target: { value: 'Big porridge' } })
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    expect(confirm).toHaveBeenCalledWith('Discard changes?')
    expect(router.state.location.pathname).toBe('/admin/items/1')

    confirm.mockReturnValue(true)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
  })

  test('test_fr18_cancel_without_changes_does_not_ask', async () => {
    const confirm = vi.spyOn(window, 'confirm')
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    const { router } = renderAt('/admin/items/1')

    await screen.findByLabelText(/^Name/)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    expect(confirm).not.toHaveBeenCalled()
  })

  test('test_fr18_add_item_with_photo_creates_then_uploads_it', async () => {
    useFakeUpload({ status: 200, body: adminItem({ item_id: 9, image_url: '/media/menu/abc.jpg' }) })
    const api = mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'POST /api/admin/menu-items': { status: 201, body: adminItem({ item_id: 9, name: 'Scone' }) },
      }),
    )
    const { router } = renderAt('/admin/items/new')

    fireEvent.change(await screen.findByLabelText(/^Name/), { target: { value: 'Scone' } })
    change(/^Description/, 'Fruit scone with jam')
    change(/^Price/, '2.50')
    change(/^Category/, 'cakes_pastries')
    await choosePhoto(photoFile())
    expect(screen.getByAltText('Preview of the chosen photo')).toHaveAttribute('src', 'blob:preview')
    expect(screen.getByLabelText(/^Image URL/)).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    const created = api.callsTo('POST /api/admin/menu-items')[0].body as Record<string, unknown>
    expect(created).not.toHaveProperty('image_url') // the server stores a placeholder
    expect(FakeXhr.sent).toHaveLength(1)
    const [xhr] = FakeXhr.sent
    expect(xhr.method).toBe('POST')
    expect(xhr.url).toBe('/api/admin/menu-items/9/image')
    expect(xhr.withCredentials).toBe(true)
    expect(xhr.headers['X-Requested-With']).toBe('XMLHttpRequest')
    expect((xhr.body?.get('file') as File).name).toBe('IMG_0001.jpg')
  })

  test('test_fr18_photo_input_accepts_only_jpeg_png_webp', async () => {
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin/items/new')

    const input = await screen.findByLabelText(/^Upload a/)
    expect(input).toHaveAttribute('type', 'file')
    expect(input).toHaveAttribute('accept', 'image/jpeg,image/png,image/webp')
  })

  test('test_fr18_wrong_type_or_too_large_photo_is_refused_before_upload', async () => {
    useFakeUpload()
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    renderAt('/admin/items/1')

    await choosePhoto(photoFile('image/svg+xml', 100, 'logo.svg'))
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a JPEG, PNG or WebP image.')
    await choosePhoto(photoFile('image/png', 5 * 1024 * 1024 + 1, 'huge.png'))
    expect(screen.getByRole('alert')).toHaveTextContent('That image is too large. The limit is 5 MB.')
    expect(screen.queryByAltText('Preview of the chosen photo')).not.toBeInTheDocument()
    expect(FakeXhr.sent).toHaveLength(0)
  })

  test('test_fr18_edit_with_only_a_new_photo_uploads_without_patching', async () => {
    useFakeUpload()
    const api = mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    const { router } = renderAt('/admin/items/1')

    await choosePhoto(photoFile('image/webp', 2048, 'cake.webp'))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin'))
    expect(api.callsTo('PATCH /api/admin/menu-items/1')).toHaveLength(0)
    expect(FakeXhr.sent.map((xhr) => xhr.url)).toEqual(['/api/admin/menu-items/1/image'])
  })

  test('test_fr18_server_photo_error_is_shown_on_the_photo_field', async () => {
    useFakeUpload({
      status: 415,
      body: { detail: { code: 'unsupported_image_type', message: 'Only JPEG, PNG and WebP images can be uploaded.' } },
    })
    mockApi(adminHandlers({ 'GET /api/admin/menu-items': { body: adminItemList() } }))
    const { router } = renderAt('/admin/items/1')

    await choosePhoto(photoFile('image/png', 2048, 'renamed.png'))
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Only JPEG, PNG and WebP images can be uploaded.')
    expect(router.state.location.pathname).toBe('/admin/items/1')
    expect(screen.getByRole('button', { name: 'Save' })).toBeEnabled()
  })

  test('test_fr18_failed_upload_after_add_opens_the_new_item_with_the_reason', async () => {
    useFakeUpload({
      status: 413,
      body: { detail: { code: 'image_too_large', message: 'That image is too large. The limit is 5 MB.' } },
    })
    mockApi(
      adminHandlers({
        'GET /api/admin/menu-items': { body: adminItemList() },
        'POST /api/admin/menu-items': { status: 201, body: adminItem({ item_id: 1 }) },
      }),
    )
    const { router } = renderAt('/admin/items/new')

    fireEvent.change(await screen.findByLabelText(/^Name/), { target: { value: 'Porridge' } })
    change(/^Description/, 'Oats, milk, honey')
    change(/^Price/, '4')
    change(/^Category/, 'breakfast')
    await choosePhoto(photoFile())
    fireEvent.click(screen.getByRole('button', { name: 'Save' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/admin/items/1'))
    expect(
      await screen.findByText(/Item saved, but the photo didn't upload\. That image is too large/),
    ).toBeInTheDocument()
  })
})
