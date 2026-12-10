import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { PrivacyPage } from './PrivacyPage'

describe('PrivacyPage (NFR12)', () => {
  it('nfr12 states what is collected, that cards are never stored, and the retention period', () => {
    render(
      <MemoryRouter>
        <PrivacyPage />
      </MemoryRouter>,
    )
    expect(screen.getByRole('heading', { level: 1, name: 'Privacy notice' })).toBeInTheDocument()
    expect(screen.getByText(/name and email address/i)).toBeInTheDocument()
    expect(screen.getByText(/never see or store your card details/i)).toBeInTheDocument()
    expect(screen.getByText(/12 months after your order/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to the menu' })).toHaveAttribute('href', '/menu')
  })
})
