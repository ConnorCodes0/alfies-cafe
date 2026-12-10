import { Navigate, type RouteObject } from 'react-router-dom'
import { CustomerLayout } from './layouts/CustomerLayout'
import { RootLayout } from './layouts/RootLayout'
import { BasketPage } from './pages/BasketPage'
import { CheckoutPage } from './pages/CheckoutPage'
import { ItemPage } from './pages/ItemPage'
import { MenuPage } from './pages/MenuPage'
import { NotFound } from './pages/NotFound'
import { OrderPage } from './pages/OrderPage'
import { QrLanding } from './pages/QrLanding'

/**
 * Customer routes (ui-design §5, diagrams/12): /t/:qrRef → /menu → /item/:id → /basket →
 * /checkout → Stripe → /order/:id. Admin routes are added in Phase 8.
 */
export const routes: RouteObject[] = [
  {
    element: <RootLayout />,
    children: [
      { path: '/t/:qrRef', element: <QrLanding /> },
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
