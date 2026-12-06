import { Link } from 'react-router-dom'
import { useDocumentTitle } from '../lib/hooks'

/**
 * Privacy notice (NFR12, UK GDPR Articles 13 and 5(1)(e)). Plain-English draft written
 * in Phase 9: the café must check the wording and the 12-month retention period before
 * go-live (BUILD_PLAN Open question 24). Reachable without a table session.
 */
// Must match CUSTOMER_DATA_RETENTION_DAYS on the backend (365 days).
const RETENTION_MONTHS = 12

export function PrivacyPage() {
  useDocumentTitle('Privacy notice')
  return (
    <main className="app-main">
      <article className="privacy">
        <h1>Privacy notice</h1>
        <p className="muted">Alfie&apos;s Café table ordering</p>

        <h2>What we collect</h2>
        <ul>
          <li>Your name and email address, so we can match your order and send your receipt.</li>
          <li>Your phone number, only if you choose to give it.</li>
          <li>Any notes you add for the kitchen, such as allergies.</li>
          <li>Your order: the table, items, prices and payment status.</li>
        </ul>
        <p>
          We never see or store your card details. You pay on Stripe&apos;s secure page, and
          Stripe tells us only whether the payment worked.
        </p>

        <h2>Why we use it</h2>
        <p>
          We use your details only to take, prepare and pay for your order and to email your
          receipt. This is needed to carry out your order (UK GDPR Article 6(1)(b)). We do not
          use them for marketing and we do not sell them.
        </p>

        <h2>Who we share it with</h2>
        <ul>
          <li>Stripe, which handles the payment.</li>
          <li>The café&apos;s till (POS) system, which receives the order for the kitchen.</li>
          <li>Our email provider, which delivers your receipt.</li>
        </ul>

        <h2>How long we keep it</h2>
        <p>
          We remove your name, email, phone number and notes from our ordering system{' '}
          {RETENTION_MONTHS} months after your order. We keep the order itself (items and
          totals, without your details) for the café&apos;s accounts.
        </p>

        <h2>Cookies</h2>
        <p>
          We use one essential cookie to remember your table and basket while you order. It is
          not used for tracking or advertising.
        </p>

        <h2>Your rights</h2>
        <p>
          You can ask to see, correct or delete your details, or complain about how we use them.
          Ask a member of staff or contact the café. You can also complain to the Information
          Commissioner&apos;s Office (ico.org.uk).
        </p>

        <p>
          <Link to="/menu">Back to the menu</Link>
        </p>
      </article>
    </main>
  )
}
