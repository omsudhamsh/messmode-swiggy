# Mess Mode — agent rules

Single source of truth for coding agents working in this repo. Read
`docs/plan/TECH_STACK_AND_BUILD_PLAN.md` before changing behaviour.

## Stack

- **Backend:** FastAPI (Python 3.12) · SQLAlchemy 2 async · Alembic · Pydantic v2 · SQLite locally / Supabase Postgres in prod.
- **Frontend:** Vite · React 19 · TypeScript · Tailwind CSS v4 · React Router 7 · TanStack Query · Motion · shadcn/ui-style primitives.
- **Providers:** `FoodProvider` interface with a deterministic `MockFoodProvider` and a Swiggy Food MCP (`SwiggyFoodProvider`). `FOOD_PROVIDER=auto|mock|swiggy` (default `auto`: active Swiggy link → live Swiggy, unlinked → mock; `mock` forces mock). Linked users never fall back to mock meals or prices.
- **Notifications:** Web Push (VAPID) → Resend email → in-app inbox. In-app always works without keys.
- **Target cost:** ₹0. Everything optional degrades gracefully (no Gemini key → manual rep entry; no VAPID/Resend → in-app inbox).

## Commands

Run from the repo root unless noted.

```powershell
# Backend (Windows venv; CI uses the same requirements.txt)
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests alembic
.\.venv\Scripts\python.exe -m app.seed --reset
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload

# Alembic (uses DATABASE_URL from backend/.env or env var)
.\.venv\Scripts\python.exe -m alembic upgrade head

# Frontend
cd frontend
npm run lint
npm run typecheck
npm run test
npm run build
npm run dev

# Regenerate OpenAPI TypeScript types from a running backend (http://localhost:8000/openapi.json)
npm run gen:api
```

Linux/macOS devs: `python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt`, same module commands.

## Rules

- **Do not edit `frontend/src/api/types.gen.ts` by hand.** It is generated from the backend OpenAPI schema (`npm run gen:api`). Every endpoint/schema change must regenerate types in the same change.
- **Business rules live in `backend/app/services/`**, not in route handlers. Routes validate, call a service, serialize.
- **Pure functions first:** matching, ranking, canonicalization, feedback weights and cohort assignment are pure and unit-tested.
- **One tap = one tap to a ready cart, never to a placed order.** Always show the confirmation sheet (address, items, total, COD, cap note) before `POST /v1/orders/confirm`.
- **`place_food_order` is not idempotent.** `confirm_order` claims the intent (`placing`) before calling the provider, and on ambiguous errors (`MCP_TIMEOUT`, `MCP_UPSTREAM`) calls `recover_order` instead of placing again. Repeat confirm returns the same order.
- **Staples never trigger the repeat rule.** `Rice`, `Curd`, `Chapati` have `is_staple=true`; `compute_match` skips them for R2.
- **Swiggy cap:** carts over ₹1000 → `CART_CAP_EXCEEDED`. COD only in the demo. Live recommendations are verified via real `update_food_cart` quotes (`pricing.to_pay` ≤ all-in budget). Swiggy failure shows an honest empty state with a note and a 120 s cooldown for transient errors; it never falls back to mock for linked users.
- **Privacy:** dislikes are never shared with restaurants; account deletion cascades. No secrets in code or logs; document env vars in `backend/.env.example` / `frontend/.env.example`.
- **Tests:** add a test for every change to matching, ranking, nudge idempotency, order idempotency, feedback weights, RBAC or the rep publish pipeline.
- **Mobile-first:** 390×844 baseline, ≥ 44 px tap targets, safe-area insets, `prefers-reduced-motion` respected, no console errors, no placeholder copy (use the copy deck in Appendix C of the plan).
- **Demo gates:** `/v1/dev/*` and `/v1/tonight?at=` only work when `demo_mode=true` and `auth_mode=dev`. Never expose them in production mode.
- **No git commit/push** unless the user asks.

## Layout

- `backend/app/main.py` — app factory, middleware, error handlers.
- `backend/app/core/` — config, time (IST helpers), errors, security, rate limit, deps.
- `backend/app/models/` — 17 tables in `core.py`, `menu.py`, `nudge.py`, `order.py`, `ops.py`.
- `backend/app/services/` — matching, ranking, canonicalize, cohort, events, menus, tonight, nudges, feedback, orders, notify, ocr, storage, swiggy_oauth.
- `backend/app/providers/food/` — `base.py`, `mock.py` (+ `mock_catalog.json`), `swiggy.py`, `registry.py`.
- `backend/app/api/` — versioned routers + `internal.py` cron endpoints.
- `backend/tests/` — shared fixtures in `conftest.py`; a temp SQLite DB per test with deterministic seed data.
- `frontend/src/` — routes in `router.tsx`; API hooks in `api/queries/`; screens under `features/`.

## Seed logins (dev auth)

`aarav@cmrcet.demo` (student, demo), `rep@cmrcet.demo` (mess rep), `admin@cmrcet.demo` (admin).
Seed week is always the current IST week, so trigger nights stay relative to "today".
