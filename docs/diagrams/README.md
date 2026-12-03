# Design diagrams (Mermaid source)

These `.mmd` files are the **current, editable versions** of the Stage One design diagrams and are what the implementation follows. If the code and a diagram disagree, either fix the code or update the diagram in the same commit.

GitHub renders Mermaid in Markdown. To render a file locally:

```bash
mmdc -i docs/diagrams/08-sequence-checkout-payment-pos.mmd -o /tmp/08.svg
```

| File | Stage One figure | Used in build phase |
|---|---|---|
| `01-system-context.mmd` | Figure 1: System Context | — (overview) |
| `02-use-case-diagram.mmd` | Figure 2: Use Case Diagram | 2–5 |
| `03-activity-main-workflow.mmd` | Figure 3: Main Workflow | 2, 4, 5, 7 |
| `04-activity-admin-workflow.mmd` | Figure 4: Admin Workflow | 3, 8 |
| `05-software-architecture.mmd` | Figure 5: Software Architecture | 0 (project structure) |
| `06-class-diagram.mmd` | Figure 6: Class Diagram | 1–5 (service/domain classes) |
| `07-sequence-qr-basket.mmd` | Figure 7: QR Code and Basket | 2 |
| `08-sequence-checkout-payment-pos.mmd` | Figure 8: Checkout, Payment and POS | 4, 5 |
| `09-sequence-auth-admin.mmd` | Figure 9: Authentication and Admin | 3 |
| `10-entity-relationship-diagram.mmd` | Figure 10: ERD | 1 |

## Differences from the images in the Stage One document

- **Figure 8 (checkout/payment/POS), the main change.** The Mermaid version adds:
  - a payment-status-unknown/timeout branch: verify the payment with the provider, and if it's still unresolved, leave it for reconciliation without retrying the charge automatically
  - a POS-acknowledgement check: if the POS doesn't confirm, the paid order is kept and the customer is told processing is pending
  - a receipt email on successful confirmation
- **Figure 3 (main workflow):** invalid QR → error message. The basket and item availability are checked again just before payment. There are separate "POS confirmed" and "POS pending" outcomes, plus a receipt email.
- **Figure 6 (class diagram):** the method is called `Order.createOrder(basket)` (it was `createFromBasket`). `Manager.addMenuItem/removeMenuItem/disableMenuItem` no longer take a `menu` argument. `PaymentService.handlePaymentResult(result)` drops the `order` argument.
- **Figure 10 (ERD):** `MANAGER ||--o{ MENU` is now one-to-many (the image showed many-to-many). Relationship labels were simplified.

## Fixes made to the supplied files

- `08-sequence-checkout-payment-pos.mmd`: three message labels contained `;`, which Mermaid sequence diagrams read as the end of a statement, so the file wouldn't render. I replaced the `;` characters with commas. Nothing else in that file was changed.

All 10 files render without errors with `@mermaid-js/mermaid-cli` 11.16.
