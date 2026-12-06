# Phase 9 non-functional tests (NFR1–NFR12)

Everything here runs against a **production-style** local stack: the backend without
`--reload`, one uvicorn worker, Postgres in Docker, seeded data, the in-memory fake payment
provider (`PAYMENT_PROVIDER=fake`) and the stub POS; the frontend as `vite build` +
`vite preview`. Results on a laptop are **indicative only**, not a guarantee for production
hosting (Phase 10).

| File | Covers |
|---|---|
| `locustfile.py` | NFR1, NFR2, NFR4: 50 customers scan → browse → search → add/update basket → checkout → fake pay → confirmation. Exits 1 if any request fails, overall p95 ≥ 3 s or add-to-basket p95 ≥ 1 s |
| `check_integrity.py` | NFR2, NFR9, FR20: after the load test, order totals = item lines, one approved payment per order, basket totals, no unpaid order at the POS |
| `e2e/core-flow.spec.ts` | NFR11: full order flow on Chromium (Chrome/Edge), Firefox, WebKit (Safari engine), Pixel 7 and iPhone 15 emulation; NFR12 privacy page |
| `e2e/responsive.spec.ts` | NFR6, NFR10: 360, 768 and 1280 px: no sideways scroll, tap targets ≥ 44 px (phone/tablet) |
| `e2e/performance.spec.ts` | NFR3: menu usable < 3 s on Lighthouse's "Slow 4G" profile (150 ms RTT, 1.6 Mbit/s, 4× CPU), cold cache |
| `loadtest-settings.txt` | Extra server settings for these runs (fake payments). No secrets |
| backend `tests/integration/test_phase9_nfr.py` | NFR2 concurrent basket, NFR7 headers + admin route sweep + secret key, NFR8 fake provider guard, NFR12 retention + no PII in logs |

## Run it

```bash
docker compose up -d db
# backend/ : once
.venv/Scripts/python -m pip install -r ../tests/nfr/requirements.txt
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.data.seed            # needs SEED_MANAGER_PASSWORD in .env
# backend/ : the server
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 \
    --no-access-log --env-file ../tests/nfr/loadtest-settings.txt

# backend/ : load test (5 min) then integrity check
.venv/Scripts/locust -f ../tests/nfr/locustfile.py --host http://127.0.0.1:8000 \
    --headless -u 50 -r 10 -t 5m --only-summary --csv ../build-logs/phase-09/locust-1worker
.venv/Scripts/python ../tests/nfr/check_integrity.py

# frontend/ : production build served on :4173 (proxies /api to :8000)
npm run build && npm run preview -- --host 127.0.0.1 --port 4173 --strictPort

# tests/nfr/ : browser tests
npm install && npx playwright install chromium firefox webkit
npx playwright test
```

The load test writes real (synthetic) orders into the **development** database. Re-seed or
reset the dev volume afterwards if you want a clean menu history.

## Results (2026-12-06, Windows 11 laptop, Postgres 16 in Docker, 1 uvicorn worker)

| Check | Threshold | Result |
|---|---|---|
| NFR1 50 users × 5 min | 0 failures, p95 < 3 s | 23,559 requests, 0 failures, p95 300 ms, max 687 ms |
| NFR4 add-to-basket | p95 < 1 s | p95 230 ms (3,548 requests) |
| NFR2 integrity after load | 0 violations | 1,756 orders, all paid and POS-confirmed, 0 violations |
| NFR3 Slow 4G + 4× CPU | < 3 s | menu usable after 1.9–2.6 s (LCP 1.8–2.6 s) over 4 runs |
| NFR11 browsers | core flow passes | Chromium, Firefox, WebKit, Pixel 7, iPhone 15: pass |
| NFR10 viewports | no overflow, ≥ 44 px | pass at 360/768/1280 after fixing the header brand link (was 27 px tall) |

## Still manual

- Real Safari on an iPhone and real Edge (NFR11); real 4G on a phone (NFR3).
- Usability with 3–5 first-time users (NFR5): see the task script in
  `docs/stage-two-implementation-report.md`.
- Legal wording of the privacy notice and the 12-month retention period (NFR12): the café.
- HTTPS + `HSTS_ENABLED=true` and security headers on the static frontend host (Phase 10).
