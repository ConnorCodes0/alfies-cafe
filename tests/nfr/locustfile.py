"""Phase 9 load test: 50 concurrent customers (NFR1, NFR2, NFR4).

Start the server with ``--env-file ../tests/nfr/loadtest-settings.txt`` (fake payments).

Each simulated customer scans a table QR code, browses the menu, opens an item, searches,
adds and updates basket lines, checks out and "pays" with the fake payment provider
(``PAYMENT_PROVIDER=fake`` on the server; a signed webhook marks the order paid exactly
as Stripe would). Then it reads the confirmation and starts again.

Run (see tests/nfr/README.md for the full recipe and thresholds):

    backend/.venv/Scripts/locust -f tests/nfr/locustfile.py --host http://127.0.0.1:8000 \
        --headless -u 50 -r 10 -t 5m --csv build-logs/phase-09/locust --only-summary

Results against a laptop with Postgres in Docker are indicative only, not a guarantee
for production hosting.
"""

import hashlib
import hmac
import json
import os
import random
import time
from decimal import Decimal
from typing import Any

from locust import HttpUser, between, events, task

# Matches app/integrations/payment/fake.py: a public test-only secret, valid only when the
# server runs with PAYMENT_PROVIDER=fake (refused in production).
WEBHOOK_SECRET = os.environ.get("LOADTEST_WEBHOOK_SECRET", "whsec_test_fake_gateway_secret")
TABLES = [f"alfies-table-{n:02d}" for n in range(1, 11)]
SEARCH_TERMS = ["latte", "tea", "cake", "toast", "vegan", "zzz-no-match"]
CUSTOMER = {
    # Synthetic details only; never real personal data.
    "customer_name": "Load Test",
    "customer_email": "loadtest@example.com",  # reserved domain (RFC 2606)
    "notes": None,
}


def signed_webhook(reference: str, order_id: int, payment_id: int, total: str) -> tuple[bytes, str]:
    """A Stripe-shaped ``checkout.session.completed`` event and its signature header."""
    body = json.dumps(
        {
            "id": f"evt_load_{reference}",
            "object": "event",
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": reference,
                    "status": "complete",
                    "payment_status": "paid",
                    "amount_total": int(Decimal(total) * 100),
                    "currency": "gbp",
                    "metadata": {"order_id": str(order_id), "payment_id": str(payment_id)},
                }
            },
        }
    ).encode()
    timestamp = int(time.time())
    digest = hmac.new(
        WEBHOOK_SECRET.encode(), f"{timestamp}.".encode() + body, hashlib.sha256
    ).hexdigest()
    return body, f"t={timestamp},v1={digest}"


class Customer(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        self.available: list[int] = []
        with self.client.post(
            "/api/sessions",
            json={"qr_reference": random.choice(TABLES)},
            name="POST /api/sessions (scan)",
            catch_response=True,
        ) as response:
            if response.status_code not in (200, 201):
                response.failure(f"scan failed: {response.status_code}")

    # --- browsing --------------------------------------------------------------------------

    def _load_menu(self) -> None:
        response = self.client.get("/api/menu", name="GET /api/menu")
        if response.ok:
            self.available = [
                item["item_id"]
                for category in response.json()["categories"]
                for item in category["items"]
                if item["is_available"]
            ]

    @task(3)
    def browse(self) -> None:
        self._load_menu()
        if self.available:
            item_id = random.choice(self.available)
            self.client.get(f"/api/menu/items/{item_id}", name="GET /api/menu/items/[id]")
        self.client.get("/api/menu/popular", name="GET /api/menu/popular")

    @task(2)
    def search(self) -> None:
        self.client.get(
            "/api/menu", params={"q": random.choice(SEARCH_TERMS)}, name="GET /api/menu?q="
        )

    # --- the full order journey -------------------------------------------------------------

    @task(2)
    def order(self) -> None:
        if not self.available:
            self._load_menu()
        if not self.available:
            return
        chosen = random.sample(self.available, k=min(len(self.available), random.randint(1, 3)))
        for item_id in chosen:
            self.client.post(
                "/api/basket/items",
                json={"item_id": item_id, "quantity": 1},
                name="POST /api/basket/items (add)",
            )
        self.client.patch(
            f"/api/basket/items/{chosen[0]}",
            json={"quantity": random.randint(2, 3)},
            name="PATCH /api/basket/items/[id]",
        )
        self.client.get("/api/basket", name="GET /api/basket")
        summary = self.client.get("/api/checkout/summary", name="GET /api/checkout/summary")
        if not summary.ok or not summary.json().get("can_checkout"):
            return

        with self.client.post(
            "/api/orders", json=CUSTOMER, name="POST /api/orders (checkout)", catch_response=True
        ) as response:
            if response.status_code != 201:
                response.failure(f"checkout failed: {response.status_code} {response.text[:80]}")
                return
            started: dict[str, Any] = response.json()

        reference = started["checkout_url"].rsplit("/", 1)[-1]
        body, signature = signed_webhook(
            reference, started["order_id"], started["payment_id"], started["total"]
        )
        self.client.post(
            "/api/payments/webhook",
            data=body,
            headers={"Stripe-Signature": signature, "Content-Type": "application/json"},
            name="POST /api/payments/webhook (fake pay)",
        )
        with self.client.get(
            f"/api/orders/{started['order_id']}",
            name="GET /api/orders/[id] (confirmation)",
            catch_response=True,
        ) as response:
            if response.ok and response.json().get("payment_status") != "paid":
                response.failure("order not paid after webhook")


@events.quitting.add_listener
def _thresholds(environment: Any, **_kwargs: Any) -> None:
    """Exit code 1 unless NFR1 (no failures, p95 < 3 s) and NFR4 (add p95 < 1 s) hold."""
    stats = environment.stats
    total = stats.total
    add = stats.get("POST /api/basket/items (add)", "POST")
    problems = []
    if total.num_failures:
        problems.append(f"{total.num_failures} failed requests")
    if total.get_response_time_percentile(0.95) >= 3000:
        problems.append("overall p95 >= 3 s (NFR1)")
    if add.num_requests and add.get_response_time_percentile(0.95) >= 1000:
        problems.append("add-to-basket p95 >= 1 s (NFR4)")
    if problems:
        print("NFR thresholds NOT met: " + "; ".join(problems))
        environment.process_exit_code = 1
    else:
        print(
            f"NFR thresholds met: {total.num_requests} requests, 0 failures, "
            f"p95 {total.get_response_time_percentile(0.95)} ms, "
            f"add-to-basket p95 {add.get_response_time_percentile(0.95)} ms"
        )
