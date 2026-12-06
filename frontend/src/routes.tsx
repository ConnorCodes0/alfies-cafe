import { Navigate, type RouteObject } from 'react-router-dom'
import { AdminLayout } from './layouts/AdminLayout'
import { AdminRoot } from './layouts/AdminRoot'
import { CustomerLayout } from './layouts/CustomerLayout'
import { RootLayout } from './layouts/RootLayout'
import { AdminItemFormPage } from './pages/admin/AdminItemFormPage'
import { AdminItemsPage } from './pages/admin/AdminItemsPage'
import { AdminLoginPage } from './pages/admin/AdminLoginPage'
import { AdminOrdersPage } from './pages/admin/AdminOrdersPage'
import { BasketPage } from './pages/BasketPage'
import { CheckoutPage } from './pages/CheckoutPage'
import { ItemPage } from './pages/ItemPage'
import { MenuPage } from './pages/MenuPage'
import { NotFound } from './pages/NotFound'
import { OrderPage } from './pages/OrderPage'
import { PrivacyPage } from './pages/PrivacyPage'
import { QrLanding } from './pages/QrLanding'

/**
 * Customer routes (ui-design §5, diagrams/12): /t/:qrRef → /menu → /item/:id → /basket →
 * /checkout → Stripe → /order/:id.
 * Admin routes (ui-design §7, Phase 8): /admin/login, then behind the auth guard
 * /admin (items), /admin/items/new, /admin/items/:id, /admin/orders. The admin area has
 * its own providers: it never loads the customer table session or basket.
 */
export const routes: RouteObject[] = [
  {
    path: '/admin',
    element: <AdminRoot />,
    children: [
      { path: 'login', element: <AdminLoginPage /> },
      {
        element: <AdminLayout />,
        children: [
          { index: true, element: <AdminItemsPage /> },
          { path: 'items/new', element: <AdminItemFormPage /> },
          { path: 'items/:id', element: <AdminItemFormPage /> },
          { path: 'orders', element: <AdminOrdersPage /> },
          { path: '*', element: <Navigate to="/admin" replace /> },
        ],
      },
    ],
  },
  {
    element: <RootLayout />,
    children: [
      { path: '/t/:qrRef', element: <QrLanding /> },
      // NFR12: readable without a table session (linked from checkout).
      { path: '/privacy', element: <PrivacyPage /> },
      {
        element: <CustomerLayout />,
        children: [
          { path: '/', element: <Navigate to="/menu" replace /> },
          { path: '/menu', element: <MenuPage /> },
          { path: '/item/:id', element: <ItemPage /> },
          { path: '/basket', element: <BasketPage /> },
          { path: '/checkout', element: <CheckoutPage /> },
          { path: '/order/:id', element: <OrderPage /> },
        ],
      },
      { path: '*', element: <NotFound /> },
    ],
  },
]
