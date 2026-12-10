# UI design — Alfie's Café ordering app

Phase 6 deliverable. It fills the "User Interface Design" section of the stage one spec and unblocks Phases 7 (customer frontend) and 8 (admin frontend).

- Screen navigation: [`diagrams/12-screen-flow.mmd`](diagrams/12-screen-flow.mmd)
- Source of the screen list, endpoints and states: `build-logs/phase-06/01-readiness.md`
- Requirement IDs: `docs/REQUIREMENTS.md`. Decisions: `docs/BUILD_PLAN.md` → Open questions (19–21 come from this phase)

## 1. Design principles

| Principle | How | Requirement |
|---|---|---|
| Phone first | Designed at 360 px wide, then widened. One-thumb reach: the main action sits in a sticky bottom bar | NFR6, NFR10, Q15 |
| Few steps to order | QR → menu → (item) → basket → checkout → pay. The basket bar is always one tap away | NFR5, NFR6 |
| Server is the source of truth | Prices, subtotals, totals, availability and `can_checkout` come from the API. The UI never calculates a total | FR13, CLAUDE.md |
| Never lose progress | Basket lives on the server against the session cookie; on reload or reconnect the UI refetches `GET /api/sessions/current` and `GET /api/basket` | Q14, NFR9 |
| Status never by colour alone | Every status uses text and/or an icon as well as colour | Q5, WCAG 1.4.1 |
| No card data in our UI | Payment happens on Stripe's hosted page | NFR8, FR17 |
| Minimal personal data | Checkout asks only for name, email and optional phone | NFR12, Q1 |

## 2. Visual language (placeholder branding)

No brand assets exist yet, so these are placeholders defined once as CSS variables (`frontend/src/styles/tokens.css`); real branding is a one-file swap. Plain CSS modules, no UI component library (smaller bundle, NFR3).

| Token | Value | Use | Contrast |
|---|---|---|---|
| `--color-primary` | `#6B4226` coffee brown | Buttons, links, active chip | White text on it ≈ 9:1 |
| `--color-bg` | `#FFF8F0` cream | Page background | Body text `#2B1D14` on it ≈ 15:1 |
| `--color-text` | `#2B1D14` | Body text | — |
| `--color-muted` | `#5F5047` | Secondary text, captions | ≈ 7:1 on cream |
| `--color-success` | `#2E7D32` | Paid / confirmed | White text ≈ 5:1 |
| `--color-warning-bg` / `--color-warning-text` | `#FFF3CD` / `#664D03` | Pending, info notes | ≈ 7:1 |
| `--color-error` | `#B3261E` | Errors, declined | White text ≈ 6:1 |
| `--color-unavailable` | `#6B6B6B` on `#EFEFEF` | Unavailable badge | ≈ 4.7:1 |
| `--font` | system font stack (`system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`) | All text, 16 px base | — |
| `--radius`, `--space-*` | 8 px radius; 4/8/16/24/32 spacing | Layout | — |

Contrast figures are targets to be checked with a contrast tool in Phase 9; any token that fails WCAG AA (4.5:1 normal text, 3:1 large text/UI) is darkened.

## 3. Layout and breakpoints

Mobile-first CSS: base styles are the phone layout, `min-width` media queries add columns.

| Breakpoint | Width | Menu grid | Basket | Header |
|---|---|---|---|---|
| Phone (base) | < 600 px | 1 column, full-width cards (image left, text right) | Sticky bottom **basket bar** ("View basket · 3 items · £12.40"), opens `/basket` | Logo, "Table 4", basket icon with count |
| Tablet | 600–1024 px | 2-column grid, image on top | Bottom bar stays; basket is still its own page | Same, category chips don't scroll if they fit |
| Desktop | > 1024 px | 3 columns (4 above 1400 px), max content width 1280 px | **Side panel** on the right of menu/item pages showing basket lines + Checkout; `/basket` still works | Same |

Admin pages are designed for tablet/desktop first but must work at phone width: the item table turns into stacked cards below 600 px.

## 4. Shared components

| Component | Shows | Notes |
|---|---|---|
| `AppHeader` | Café name, "Table N" (from session), basket icon + `item_count` badge | Badge has `aria-label="Basket, 3 items"` |
| `BasketBar` (phone/tablet) | `item_count`, `total`, "View basket" | Hidden when the basket is empty and on basket/checkout pages |
| `BasketPanel` (desktop) | Basket lines, total, Checkout | Same data as the basket page |
| `ItemCard` | Image, name, price, `StarRating`, `UnavailableBadge` | Whole card is one link to item detail |
| `StarRating` | Read-only stars with half stars + number ("4.5") or "No ratings yet" | Text alternative "Rated 4.5 out of 5" |
| `StarInput` | 5 tappable stars | Radio group under the hood (keyboard arrows) |
| `UnavailableBadge` | ⊘ icon + the word **"Unavailable"** | See §6 |
| `QuantityStepper` | − [n] + | 44 × 44 px buttons; min 1, max 99; `+` disabled for unavailable lines |
| `Money` | Formats a two-decimal API string as `£x.xx` | Formats only, never calculates |
| `Banner` (info / warning / error) | Icon + title + text + optional action | `role="status"` (info) or `role="alert"` (error) |
| `Spinner` / `Skeleton` | Loading placeholder | Skeleton cards on menu; `aria-busy` on the region |
| `Toast` | Short messages ("Added to basket", "You're offline") | `aria-live="polite"`, auto-hide 4 s |
| `ConfirmDialog` | Title, message, Confirm / Cancel | Native `<dialog>`, focus trapped, Esc = Cancel |
| `FullPageMessage` | Icon, heading, text, optional button | Invalid QR, session expired, not authorised, 404 |

**Global states (every customer page):**

| State | Trigger | UI |
|---|---|---|
| Loading | Any first fetch | Skeleton/spinner; buttons that submit show a spinner and are disabled to stop double taps |
| Offline / network loss | `fetch` throws, `navigator.onLine = false` | Toast "You're offline — your basket is saved"; on reconnect refetch session + basket (Q14) |
| Session expired / missing | 401 `session_expired` / `session_required` | `FullPageMessage`: "Your table session has ended. Please rescan the QR code on your table." |
| Unexpected error | 5xx | Banner "Something went wrong. Please try again." with Retry |

---

## 5. Customer screens

Wireframes are at phone width (~360 px). `[ ]` = button, `( )` = chip, `[____]` = input, `★` = star.

### 5.1 QR landing — `/t/:qrRef`

- **Purpose:** turn the QR reference into a table session, then go to the menu.
- **Requirements:** FR1, FR2, UC-1, UC-2, NFR3.
- **Data:** `table_number`, `expires_at` from `POST /api/sessions` (`GET /api/sessions/current` on reload).
- **Actions:** none (automatic redirect with `replace` so Back doesn't re-create the session).

```
+------------------------------+
|        Alfie's Café          |
|                              |
|            (  ◌  )           |
|     Finding your table…      |
|                              |
+------------------------------+
```

| State | UI |
|---|---|
| Loading | Spinner + "Finding your table…" |
| Success | Redirect to `/menu` |
| 404 `invalid_qr` | `FullPageMessage`: "We couldn't recognise this table code. Please ask a member of staff, or order at the till." |
| Network error | "Can't connect. Check your signal and [Try again]" |

### 5.2 Menu — `/menu`

- **Purpose:** browse, filter by category, search and find popular items.
- **Requirements:** FR3, FR6, FR7, FR8, FR9, UC-1, UC-4, UC-5, NFR3, NFR5, NFR6.
- **Data:** table number; categories (code + label, empty ones hidden); items (image, name, price, `average_rating`, `is_available`); `result_count`, `message`; popular items (`GET /api/menu/popular?limit=5`).
- **Actions:** type in search (debounced 300 ms, `?q=`), tap a category chip (`?category=`), tap a card → item detail, tap basket bar → basket.

```
+------------------------------+
| Alfie's Café   Table 4  🛒 3 |
+------------------------------+
| [🔍 Search the menu_______ ] |
| (All)(Breakfast)(Lunch)(Li..>|  <- scrolls sideways
|                              |
| Popular right now            |
| +------+ +------+ +------+   |  <- scrolls sideways
| | img  | | img  | | img  |   |
| |Latte | |Scone | |Toast.|   |
| |£3.20 | |£2.50 | |£6.00 |   |
| +------+ +------+ +------+   |
|                              |
| Breakfast                    |
| +--------------------------+ |
| | [img] Full breakfast     | |
| |       £9.50   ★★★★½ 4.5  | |
| +--------------------------+ |
| +--------------------------+ |
| | [img] Porridge  ░░░░░░░  | |  <- faded image
| |       £4.00   ★★★★☆ 4.0  | |
| |       ⊘ UNAVAILABLE       | |
| +--------------------------+ |
|            …                 |
+------------------------------+
| View basket · 3 items £12.40 |  <- sticky BasketBar
+------------------------------+
```

| State | UI |
|---|---|
| Loading | 4 skeleton cards; chips and search shown immediately |
| No results (`result_count = 0`) | Empty state with the API `message` (e.g. "No items match 'vegan'") + [Clear search] which resets `q` and category |
| Empty category | Chip not shown |
| Popular list empty / fails | Section hidden (FR9 is a "could") |
| Unavailable item | Card stays visible with the §6 treatment |
| Session expired | Global state |

URL keeps `q` and `category` so Back and reload restore the view.

### 5.3 Item detail — `/item/:id`

- **Purpose:** show full item info and add it to the basket.
- **Requirements:** FR4, FR5, FR6, FR10, FR11, UC-3, UC-4, UC-6, NFR4.
- **Data:** image, name, description, price, `average_rating` (1–5 stars), `is_available` (`GET /api/menu/items/{id}`).
- **Actions:** choose quantity (1–99), [Add to basket] → `POST /api/basket/items {item_id, quantity}`, Back to menu.

```
+------------------------------+
| ← Menu          Table 4  🛒 3|
+------------------------------+
| +--------------------------+ |
| |          image           | |
| +--------------------------+ |
| Flat white                   |
| ★★★★½ 4.5 (Rated 4.5 of 5)   |
| £3.40                        |
| Double shot of espresso with |
| steamed whole milk.          |
|                              |
| Quantity   [ − ]  2  [ + ]   |
|                              |
| [     Add 2 to basket      ] |
+------------------------------+
```

Add button label: "Add 2 to basket" (no client-side total; the basket total comes from the API). After success: toast "Added to basket", the badge and basket bar update from the response, and the user stays on the page (Back returns to the menu with filters kept).

| State | UI |
|---|---|
| Loading | Image skeleton + text skeleton |
| 404 `item_not_found` (or soft-deleted) | `FullPageMessage` "This item is no longer on the menu" + [Back to menu] |
| Unavailable | §6 treatment; stepper hidden; button replaced by disabled "Currently unavailable" |
| 409 `item_unavailable` on add (became unavailable meanwhile) | Error banner "Sorry, this item has just become unavailable"; page refetches |
| Adding | Button shows spinner, disabled (NFR4 target < 1 s) |
| No ratings | "No ratings yet" instead of stars |

### 5.4 Basket — `/basket`

- **Purpose:** review and change basket contents before checkout.
- **Requirements:** FR10, FR11, FR12, FR13, FR14, UC-7, UC-8, NFR4, Q6.
- **Data:** lines (name, unit price, quantity, subtotal, `is_available`), `total`, `item_count`, `is_empty`, `can_checkout` (`GET /api/basket`).
- **Actions:** change quantity (`PATCH /api/basket/items/{item_id}`), [Remove] (`DELETE …`), [Checkout], [Browse menu].

```
+------------------------------+
| ← Menu   Your basket  Table 4|
+------------------------------+
| Flat white                   |
| £3.40 each                   |
| [ − ]  2  [ + ]     £6.80    |
| [Remove]                     |
|------------------------------|
| Porridge                     |
| ⚠ Unavailable — please       |
|   remove this item           |
| £4.00 each                   |
| [ − ]  1  [+̶]       £4.00    |
| [Remove]                     |
|------------------------------|
| Items: 3                     |
| Total             £10.80     |
+------------------------------+
| [        Checkout          ] |  <- disabled while any line is unavailable
+------------------------------+     or basket is empty (can_checkout)
```

Every change re-renders from the API response (lines, subtotals, total). While a change is in flight the line's stepper is disabled; there are no optimistic totals. Quantity 1 → "−" becomes a bin icon that removes the line (no PATCH 0).

| State | UI |
|---|---|
| Loading | Skeleton lines |
| Empty (`is_empty`) | Cup illustration, "Your basket is empty", [Browse menu]; Checkout disabled with the text "Add an item to check out" (FR14) |
| Unavailable line | Warning text + ⚠ icon inside the line, `+` disabled; can reduce/remove only; Checkout disabled with "Remove unavailable items to continue" |
| 409 on increase | Banner with the API message; refetch |
| 422 `quantity_out_of_range` | Inline "Maximum 99" |
| Price changed since added | Line shows the new API price (FR13); no extra UI needed |

### 5.5 Checkout — `/checkout`

- **Purpose:** final review, collect contact details and notes, start payment.
- **Requirements:** FR14, FR15, FR16, FR17, UC-9, UC-10, NFR8, NFR12, Q1, Q7, Q8.
- **Data:** review lines + total + `problems[]` (`GET /api/checkout/summary`); form fields.
- **Actions:** [Edit basket], [Pay by card] → `POST /api/orders` → redirect to `checkout_url`.

```
+------------------------------+
| ← Basket   Checkout  Table 4 |
+------------------------------+
| Your order                   |
| 2 × Flat white       £6.80   |
| 1 × Scone            £2.50   |
| Total                £9.30   |
| [Edit basket]                |
|------------------------------|
| Your details                 |
| Name *                       |
| [__________________________] |
| Email * (for your receipt)   |
| [__________________________] |
| Phone (optional)             |
| [__________________________] |
|                              |
| Notes for the kitchen        |
| Please tell us about any     |
| allergies, dietary needs or  |
| changes to your food.        |
| [__________________________] |
| [__________________________] |
|                              |
| We use your details only for |
| this order. Privacy notice → |
|                              |
| Card, Apple Pay, Google Pay. |
| Paying cash? Order at till.  |
+------------------------------+
| [   Pay £9.30 by card  🔒  ] |
+------------------------------+
```

| State | UI |
|---|---|
| Loading | Skeleton summary; form usable once summary loads |
| Empty basket | Redirect to `/basket` (FR14) |
| `problems[]` non-empty / 409 on `POST /api/orders` | Error banner at top listing each problem ("Porridge is no longer available") + [Back to basket]; Pay disabled |
| 422 `validation_error` | Inline errors under each field ("Enter your name", "Enter a valid email"), focus moves to the first error; also validated client-side before submit |
| Submitting | Pay button spinner + "Taking you to secure payment…", disabled (no double submit) |
| 409 `payment_in_progress` / `payment_unresolved` | Warning banner "We're still confirming a previous payment. Please don't pay again." + link to that order's confirmation if known |
| 409 `order_already_paid` | Redirect to `/order/:id` |

Field rules: name required (max 100), email required (max 254, `type="email"`, `autocomplete="email"`), phone optional (max 30, `type="tel"`), notes optional. No card fields here (NFR8).

### 5.6 Stripe hosted checkout (external)

Not designed by us. Success returns to `/order/:id?session_id=…`; cancel returns to `/basket`.

### 5.7 Confirmation — `/order/:id`

- **Purpose:** confirm the order and its payment/POS status; retry after a decline; rate items.
- **Requirements:** FR17, FR20, Q9, UC-10, NFR9; ratings (project objective, Open question 4).
- **Data:** order number, total, lines, notes, `payment_status`, `pos_status`, `status_message`, `can_retry_payment` (`GET /api/orders/{id}`).
- **Actions:** [Try again] → `POST /api/orders/{id}/payments` → `checkout_url`; [Order something else] → menu; rate items.

```
+------------------------------+
| Alfie's Café        Table 4  |
+------------------------------+
|         ✔ Order placed       |
|      Order number #1042      |
|        Total paid £9.30      |
| A receipt is on its way to   |
| your email.                  |
|------------------------------|
| 2 × Flat white       £6.80   |
| 1 × Scone            £2.50   |
| Notes: no butter please      |
|------------------------------|
| Rate your items              |
| Flat white   ☆ ☆ ☆ ☆ ☆       |
| Scone        ★ ★ ★ ★ ☆ ✔ Thanks|
|------------------------------|
| [   Order something else   ] |
+------------------------------+
```

| State (`payment_status` / `pos_status`) | UI |
|---|---|
| Loading | Spinner "Checking your order…" |
| `pending` | Info banner "We're confirming your payment — please don't pay again." Auto-refresh every 3 s for up to 60 s, then "Still checking. You can safely close this page; staff can help." |
| `unresolved` | Warning banner with `status_message`; no retry button (never charge again automatically) |
| `declined` and `can_retry_payment` | Error card "✖ Payment declined. You haven't been charged." + [Try again] |
| `paid`, `pos_status = confirmed` | Success (wireframe above) |
| `paid`, `pos_status ≠ confirmed` | Success + info note "Payment received. We're sending your order to the kitchen — staff have been notified if there's a delay." (`status_message`) |
| 404 / wrong session | `FullPageMessage` "We couldn't find this order" |
| Retry 409 `order_already_paid` | Refetch and show paid state |

**Rating section** (shown only when paid; hidden until the Phase 7 rating endpoint exists, see Open question 19): one `StarInput` per line, submits on tap, then shows "✔ Thanks" and becomes read-only (`is_rated`). One rating per line.

---

## 6. "Unavailable" treatment (client Q5, FR6, UC-4)

Unavailable (`is_available = false`) items **stay visible** (Q5, diagram 04). Soft-deleted items are hidden. The treatment works in greyscale and for screen readers:

1. **Text badge** — the word "Unavailable" in uppercase with a ⊘ icon, on the card and the detail page (not colour alone).
2. **Reduced emphasis** — image desaturated (`filter: grayscale(1)`) and 60 % opacity; name and price keep full-contrast text so they stay readable.
3. **No add action** — the detail page replaces the stepper and Add button with a disabled "Currently unavailable" button (`aria-disabled="true"`, explained by the badge).
4. **Accessible name** — the card link reads "Porridge, £4.00, unavailable".
5. **Order** — unavailable items stay in their normal position (no jumping) so customers aren't confused.
6. **Basket** — a line that became unavailable shows "⚠ Unavailable — please remove this item" in text, `+` disabled, Checkout disabled with an explanation.

---

## 7. Admin screens

Admin is under `/admin`, uses the same tokens with a plain header ("Alfie's Café — Admin", manager name, [Log out]). Every admin page calls `GET /api/admin/me` first; 401 → login, 403 → "Not authorised" (NFR7).

### 7.1 Login — `/admin/login`

- **Purpose:** authenticate the manager.
- **Requirements:** FR18, NFR7, UC-11, Q10.
- **Data/actions:** username, password → `POST /api/admin/login`.

```
+------------------------------+
|   Alfie's Café — Admin       |
|                              |
| Username                     |
| [__________________________] |
| Password                     |
| [______________________] 👁  |
|                              |
| [         Log in           ] |
+------------------------------+
```

| State | UI |
|---|---|
| Submitting | Button spinner, disabled |
| 401 `invalid_credentials` | Error "Username or password is incorrect" (generic), password cleared, focus to password |
| 429 `too_many_attempts` | "Too many attempts. Try again in m:ss" countdown from `Retry-After`; button disabled until 0 |
| 422 | Inline "Enter your username" / "Enter your password" |
| Already logged in | Redirect to `/admin` |

### 7.2 Item list (dashboard) — `/admin`

- **Purpose:** see every menu item, toggle availability, go to add/edit/delete.
- **Requirements:** FR6, FR18, FR19, UC-12, UC-13, UC-14, Q11.
- **Data:** name, category label, price, rating, `is_available` (`GET /api/admin/menu-items`).
- **Actions:** [+ Add item], availability toggle (`POST …/{id}/disable` / `/enable`), [Edit], [Delete], filter by category, [Orders needing attention], [Log out].

```
+------------------------------+
| Admin        Sam  [Log out]  |
+------------------------------+
| [+ Add item] [Orders (2) ⚠]  |
| Category: [All          ▾]   |
|------------------------------|  <- phone: stacked cards
| Full breakfast   Breakfast   |
| £9.50   ★ 4.5                |
| Available [●━━] On           |
| [Edit] [Delete]              |
|------------------------------|
| Porridge         Breakfast   |
| £4.00   ★ 4.0                |
| Available [━━○] Off          |
| ⊘ Hidden from ordering       |
| [Edit] [Delete]              |
+------------------------------+
```

Desktop shows the same data as a table: Name | Category | Price | Rating | Available | Actions.

| State | UI |
|---|---|
| Loading | Skeleton rows |
| No items | "No menu items yet" + [Add your first item] |
| Toggling | Switch disabled + spinner until the response; switch label "On"/"Off" in text (not colour alone) |
| Toggle failed | Switch reverts, error toast |
| 401 `auth_required` | Redirect to login with "Your session has ended, please log in again" |
| 403 `forbidden` | "Not authorised" page |

### 7.3 Add / edit item — `/admin/items/new`, `/admin/items/:id`

- **Purpose:** create an item, or change any field including price.
- **Requirements:** FR18, UC-12, Open question 13.
- **Data:** name, description, price, image URL, category (select of 6 labels), available checkbox.
- **Actions:** [Save] → `POST /api/admin/menu-items` or `PATCH …/{id}`; [Cancel].

```
+------------------------------+
| ← Items     Edit item        |
+------------------------------+
| Name *                       |
| [Porridge__________________] |
| Description                  |
| [Oats, milk, honey_________] |
| Price (£) *                  |
| [4.00______]                 |
| Image URL                    |
| [https://…_________________] |
| [preview]                    |
| Category *                   |
| [Breakfast              ▾]   |
| [x] Available to order       |
|                              |
| [  Save  ]   [ Cancel ]      |
+------------------------------+
```

| State | UI |
|---|---|
| Loading (edit) | Form skeleton |
| 422 `validation_error` | Inline errors per field (e.g. "Price must be 0 or more with up to 2 decimal places"); focus to first error |
| Saving | Save spinner, disabled |
| Saved | Back to list with toast "Saved" |
| 404 | "This item no longer exists" + [Back to items] |
| Unsaved changes + Cancel/Back | Confirm "Discard changes?" |

Category options: from the API response's `categories` (Open question 20, added in Phase 8); otherwise the 6 fixed codes/labels from Open question 1.

Phase 8 note (Open question 23): Description and Image URL are also required (*), because the backend rejects blanks.

### 7.4 Delete confirmation (modal)

- **Purpose:** stop accidental deletes.
- **Requirements:** FR19, UC-13.
- **Flow:** [Delete] → `POST …/{id}/delete-request` → modal → [Delete item] → `DELETE …/{id}` with `confirmation_token`.

```
+------------------------------+
|  Delete "Porridge"?          |
|                              |
|  It will be removed from the |
|  menu and from any open      |
|  baskets. Past orders keep   |
|  it. Tip: use "Available"    |
|  to hide it temporarily.     |
|                              |
|  [ Cancel ]  [ Delete item ] |  <- Delete in error colour + text
+------------------------------+
```

| State | UI |
|---|---|
| Opening | Spinner in the Delete button while the token is requested |
| Deleting | Confirm button spinner, both buttons disabled |
| Success | Modal closes, row removed, toast "Porridge deleted" |
| 409 `confirmation_invalid` / 428 | "This confirmation expired. Please confirm again." — modal re-requests a token |
| Cancel / Esc | Closes, focus returns to the row's Delete button |

### 7.5 Orders needing attention — `/admin/orders` (optional)

- **Purpose:** show paid orders not yet confirmed by the POS and unresolved payments.
- **Requirements:** FR20, NFR9.
- **Data:** `GET /api/admin/orders/undelivered`, `GET /api/admin/reconciliation` (no customer personal data).
- **Actions:** [Retry POS] → `POST /api/admin/orders/{id}/pos-retry`.

```
+------------------------------+
| ← Items   Orders needing     |
|           attention          |
+------------------------------+
| #1042  Table 4  £9.30        |
| POS: pending (3 attempts)    |
| Last try 12:04   [Retry POS] |
|------------------------------|
| Unresolved payments          |
| #1040  Table 2  £5.60        |
| Payment: unresolved          |
+------------------------------+
```

| State | UI |
|---|---|
| Nothing to show | "✔ All paid orders have reached the POS" |
| Retrying | Button spinner; then refresh the row |
| 409 `order_not_paid` | Inline error |

### 7.6 Logout and not authorised

[Log out] → `POST /api/admin/logout` → `/admin/login` with "You've logged out". "Not authorised" uses `FullPageMessage` with [Back to login].

---

## 8. Accessibility checklist (WCAG 2.2 AA)

| Area | Rule | Check in |
|---|---|---|
| Contrast | Text ≥ 4.5:1, large text and UI parts (borders, icons, focus ring) ≥ 3:1 against their background | Phase 9 (axe / contrast tool) |
| Not colour alone | Unavailable, errors, payment/POS status and toggles all have text or icons as well as colour | Phase 7/8 component tests |
| Tap targets | Every interactive element ≥ 44 × 44 px (stepper, chips, stars, close buttons); ≥ 8 px between targets | Phase 9 responsive check |
| Labels | Every input has a visible `<label>`; required fields marked "*" and `aria-required`; errors linked with `aria-describedby`; icon-only buttons have `aria-label` (basket, stepper ±, password eye) | Phase 7/8 RTL tests (`getByLabelText`) |
| Images | Item images have `alt` = item name; decorative images `alt=""` | Phase 7 |
| Focus order | DOM order = visual order: header → search → chips → popular → items → basket bar. Checkout: summary → name → email → phone → notes → Pay. Modals trap focus and return it on close | Phase 9 keyboard pass |
| Focus visible | 3 px focus ring in `--color-primary` with 2 px offset; never `outline: none` without a replacement | Phase 9 |
| Headings & landmarks | One `<h1>` per page; `<header>`, `<main>`, `<nav>` (chips), `<footer>` (basket bar) | Phase 7 |
| Live regions | Basket count/total changes and toasts announced via `aria-live="polite"`; errors `role="alert"` | Phase 7 |
| Zoom & reflow | Usable at 200 % zoom and 320 px width with no horizontal scroll (except chip/popular strips) | Phase 9 |
| Motion | Respect `prefers-reduced-motion` (no skeleton shimmer, no auto-scrolling) | Phase 7 |
| Language & text | `lang="en-GB"`, £ formatting, plain-English messages, 16 px minimum body text (also avoids iOS input zoom) | Phase 7 |
| Timeouts | Session expiry and lockout show clear text; no silent timeouts | Phase 7/8 |

## 9. Gaps carried into Phases 7/8

| Gap | Plan | Open question |
|---|---|---|
| No rating submission endpoint, no `is_rated` / order-line id on `OrderOut.items` | Add `POST /api/orders/{id}/ratings` in Phase 7; rating section hidden until then | 19 |
| No category list endpoint for the admin form | **Done (Phase 8):** `categories` added to `GET /api/admin/menu-items`; the form falls back to the fixed 6 codes | 20, 23 |
| `OrderOut` has no `table_number` | Optional; confirmation header falls back to the session's table number | 20 |
| `UnresolvedPaymentOut` (reconciliation) has no `table_number`, but §7.5 shows one | **Done (Phase 8):** `table_number` added | 23 |
| Placeholder branding | Tokens in one CSS file; swap when the café supplies assets | 21 |
