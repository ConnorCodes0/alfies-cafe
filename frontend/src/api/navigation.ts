/**
 * Leaves the app for Stripe's hosted checkout page (Open question 17). Card details are
 * entered only on Stripe's page, never in our UI (NFR8). Kept in its own module so tests
 * can replace it.
 */
export function redirectToPayment(checkoutUrl: string): void {
  window.location.assign(checkoutUrl)
}
