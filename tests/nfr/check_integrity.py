"""Database integrity check to run after the load test (NFR2, NFR9).

Run from backend/ (uses DATABASE_URL from backend/.env):

    .venv/Scripts/python ../tests/nfr/check_integrity.py

Exits 1 if any check finds a violation. Prints counts only (no customer details, NFR12).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from sqlalchemy import create_engine, text  # noqa: E402

from app.core.config import get_settings  # noqa: E402

CHECKS: dict[str, str] = {
    "order total != sum of its item lines": """
        SELECT count(*) FROM customer_order o
        WHERE o.total <> (SELECT coalesce(sum(i.quantity * i.unit_price), 0)
                          FROM order_item i WHERE i.order_id = o.order_id)""",
    "order with no items": """
        SELECT count(*) FROM customer_order o
        WHERE NOT EXISTS (SELECT 1 FROM order_item i WHERE i.order_id = o.order_id)""",
    "order with more than one approved payment": """
        SELECT count(*) FROM (SELECT order_id FROM payment WHERE status = 'approved'
                              GROUP BY order_id HAVING count(*) > 1) d""",
    "paid order without an approved payment": """
        SELECT count(*) FROM customer_order o WHERE o.payment_status = 'paid'
        AND NOT EXISTS (SELECT 1 FROM payment p
                        WHERE p.order_id = o.order_id AND p.status = 'approved')""",
    "approved payment amount != order total": """
        SELECT count(*) FROM payment p JOIN customer_order o ON o.order_id = p.order_id
        WHERE p.status = 'approved' AND p.amount <> o.total""",
    "basket total != sum of its lines": """
        SELECT count(*) FROM basket b
        WHERE b.total <> (SELECT coalesce(sum(bi.quantity * bi.unit_price), 0)
                          FROM basket_item bi WHERE bi.basket_id = b.basket_id)""",
    "duplicate basket line for one item": """
        SELECT count(*) FROM (SELECT basket_id, item_id FROM basket_item
                              GROUP BY basket_id, item_id HAVING count(*) > 1) d""",
    "unpaid order sent to the POS (FR20)": """
        SELECT count(*) FROM customer_order
        WHERE payment_status <> 'paid' AND pos_status IN ('sent', 'confirmed')""",
}

INFO: dict[str, str] = {
    "orders": "SELECT count(*) FROM customer_order",
    "paid orders": "SELECT count(*) FROM customer_order WHERE payment_status = 'paid'",
    "paid orders confirmed by the POS": (
        "SELECT count(*) FROM customer_order "
        "WHERE payment_status = 'paid' AND pos_status = 'confirmed'"
    ),
}


def main() -> int:
    engine = create_engine(get_settings().database_url)
    failed = False
    with engine.connect() as conn:
        for label, sql in INFO.items():
            print(f"{label}: {conn.execute(text(sql)).scalar_one()}")
        for label, sql in CHECKS.items():
            count = conn.execute(text(sql)).scalar_one()
            print(f"[{'OK' if count == 0 else 'FAIL'}] {label}: {count}")
            failed = failed or count > 0
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
