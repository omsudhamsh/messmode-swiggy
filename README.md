# Mess Mode

Prototype for **Swiggy Food for Thought 2.0**.

Mess Mode helps hostel students decide whether to eat at the mess or order outside. It connects the weekly mess menu and a student's dish preferences to dinner-time recommendations, with a reviewable cart and a clear confirmation step before an order is placed.

## The problem

Hostel students decide every day whether to eat at the mess or order outside. The menu may be on a notice board, in WhatsApp, or in a menu app, while ordering happens elsewhere. Nothing connects the menu to the student's decision at dinner time.

## How Mess Mode works

1. **Menu upload:** A campus rep uploads a photo of the weekly menu. OCR can extract the dishes; the rep reviews and corrects them before publishing the menu for the hostel.
2. **Taste setup:** Students choose dishes they would rather skip and set meal preferences such as budget and diet.
3. **Menu matching:** Mess Mode compares published meals with a student's skip list. It only recommends alternatives when a relevant dish is on the menu.
4. **Dinner recommendations:** The app presents up to three affordable alternatives, ranked by price, speed, and value. The local demo uses seeded sample meals; live availability and totals must be checked with Swiggy.
5. **Review and order:** Students review the restaurant, items, address, total, and Cash on Delivery (COD) before confirming. The live Swiggy provider places an order only after confirmation; the mock provider simulates the flow.
6. **Feedback and activity:** Students can record dinner decisions and view their saved order and feedback history.

For the CMR Kandlakoya demo, dinner is configured for 7:00 PM IST and the nudge is scheduled 90 minutes earlier. The included campus, hostel, menu, and meal data are illustrative and should be confirmed with campus staff before a pilot.

## Swiggy Food MCP

The optional live provider uses these documented Swiggy Food MCP tools:

- `get_addresses`
- `search_restaurants`
- `search_menu`
- `get_restaurant_menu` (when search results need restaurant metadata)
- `update_food_cart`
- `get_food_cart`
- `flush_food_cart` (clears the temporary cart built to quote a meal)
- `get_payment_options`
- `place_food_order` (only after the student confirms the order)
- `get_food_orders` (recovery after an ambiguous placement result)
- `track_food_order`

Every live recommendation is priced by building a real one-item cart and reading `pricing.to_pay`, so the all-in budget check includes item price, delivery, taxes, and fees. Linked users never see mock meals or fallback prices: if live Swiggy data is unavailable or nothing fits the all-in cap, Tonight shows an honest empty state with the reason.

COD is the only payment method offered by this prototype. Order placement is not idempotent, so ambiguous provider errors are checked for an existing order rather than blindly placing a second one.

## Provider modes

- **Auto (default):** Users with an active Swiggy OAuth link get the live Swiggy Food MCP provider; unlinked users get the deterministic seeded catalog.
- **Swiggy:** Same selection as `auto` — live Swiggy for linked users, seeded catalog for unlinked users.
- **Mock:** Forces the seeded catalog for everyone, suitable for local development and demos without Swiggy access.

Set `FOOD_PROVIDER=auto`, `FOOD_PROVIDER=mock`, or `FOOD_PROVIDER=swiggy` in the backend environment. The mock provider is generated demo data, not a replay of recorded live MCP responses.

## Tech stack

- **Frontend:** Vite, React 19, TypeScript, Tailwind CSS v4, React Router, TanStack Query, and PWA support.
- **Backend:** FastAPI, Python 3.12, Pydantic v2, and SQLAlchemy 2 async.
- **Database:** SQLite for local development; Supabase Postgres for production.
- **Authentication:** Clerk Google OAuth for configured deployments; development mode provides demo sign-in. Student Google accounts must have a verified `.ac.in` or `.edu.in` primary email. This checks access to an academic-domain mailbox, not enrollment at the selected college.
- **College directory:** A bundled AICTE engineering/technology institution snapshot. It is self-disclosed data and may not include every institution; college selection does not verify enrollment.
- **Menu OCR:** Optional Gemini extraction, then RapidOCR fallback; manual entry is available when OCR is not configured.
- **Dish matching:** `rapidfuzz`-based canonicalization against the project's dish catalog.
- **Food providers:** A deterministic mock provider and an optional Swiggy Food MCP adapter, behind the same interface.
- **Notifications:** In-app inbox is always available; Web Push and email are optional.

## Prototype scope

**Included:** student onboarding, college and hostel selection, menu upload/review/publishing, menu matching, dinner recommendations, cart review, confirmed COD order flow, feedback, and activity history.

**Not included:** online payments, automatic order placement without confirmation, a rider-side app, or direct integration with mess contractors.

## Run locally

Requirements: Python 3.12 and Node.js 20.9 or later.

### Backend

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The backend uses local SQLite, development authentication, and `FOOD_PROVIDER=auto` by default (live Swiggy for linked users, seeded mock catalog for unlinked users). API docs are available at [http://localhost:8000/docs](http://localhost:8000/docs). Run `alembic upgrade head` again after pulling schema changes; `auto_create_tables` only creates missing tables and does not alter existing ones.

Demo menus are weekly. On an existing local database, `python -m app.seed --ensure-current-week` adds the published menu for the current week only when it is missing and leaves accounts, Swiggy links, orders, and prior menus untouched. Use `--reset` only when you want to wipe local data.

### Frontend

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

The Vite dev server prints the local URL when it starts. Backend and frontend settings are documented in [backend/.env.example](backend/.env.example) and [frontend/.env.example](frontend/.env.example). Keep real credentials in local environment files, not in source control. Clerk Google sign-in and live Swiggy access require their respective dashboard/OAuth configuration.

If the backend runs on another port, set `VITE_API_BASE_URL` in `frontend/.env.local` and keep `API_BASE_URL`, `WEB_BASE_URL`, `SWIGGY_REDIRECT_URI`, and `CORS_ORIGINS` in `backend/.env` on the same origins. Mess Mode remembers the frontend origin that started Swiggy linking and returns there after the callback, so sign-in state stays on the origin you started from (for example `http://localhost:5173` or `http://127.0.0.1:5173`).

## Deploy

The stack deploys cleanly as a Dockerized FastAPI API plus a static Vite PWA.

### Backend (Docker / Render)

`backend/Dockerfile` runs `alembic upgrade head` through `backend/docker-entrypoint.sh` and then Uvicorn on `$PORT`. Point Render (or any Docker host) at `backend/` with health check path `/health`; `/ready` also checks the database.

A fresh database has migrations but no campus mess, dishes, or weekly menu. For the first deploy, set `SEED_DEMO_DATA=true` once so the entrypoint runs `python -m app.seed` after migrations. It seeds the CMRCET (CMR College of Engineering & Technology) Block A hostel, the canonical dish catalog, the current week's published menu, and the demo cohort. The seed is idempotent and skips when the campus already exists, so it never overwrites live data; set `SEED_DEMO_DATA=false` (or remove it) after the first successful boot. To seed manually instead, run `python -m app.seed` against the production `DATABASE_URL` (never pass `--reset` in production). For a mock-only public demo without a rep publishing menus, run `python -m app.seed --ensure-current-week` each week (or redeploy once with `SEED_DEMO_DATA=true`); it only adds the missing published menu for that week and preserves accounts, Swiggy links, orders, and older menus.

Set these environment variables on the host (never commit them):

- **Core:** `APP_ENV=production`, `AUTO_CREATE_TABLES=false`, `DATABASE_URL=postgresql+asyncpg://...`, `API_BASE_URL=https://<api-host>`, `WEB_BASE_URL=https://<web-host>`, `CORS_ORIGINS=https://<web-host>`, `APP_BUILD_SHA=<commit>`, `DEMO_MODE=false`, `DEV_AUTH_ENABLED=false`, `SEED_DEMO_DATA=true` (first boot only).
- **Auth:** `AUTH_MODE=clerk` (or `dual` while legacy Supabase sessions remain), `CLERK_ISSUER_URL`, `CLERK_JWKS_URL`, `CLERK_SECRET_KEY`; Supabase auth/storage variables if using Supabase.
- **Secrets:** `TOKEN_ENCRYPTION_KEY` (Fernet key — generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`), `INTERNAL_CRON_SECRET` (long random string — generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`).
- **Swiggy:** `FOOD_PROVIDER=auto` (default) or `swiggy` enables the live MCP provider for linked users; use `mock` only to force the seeded demo catalog. Set `SWIGGY_REDIRECT_URI=https://<api-host>/v1/integrations/swiggy/callback`, optional `SWIGGY_CLIENT_ID`. Register the production callback with Swiggy and keep the exact URI in sync.
- **Optional:** `STORAGE_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET`; `GEMINI_API_KEY`; `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT`; `RESEND_API_KEY`, `EMAIL_FROM`.

Production boots fail fast if `AUTH_MODE=dev`, `DEMO_MODE=true`, `TOKEN_ENCRYPTION_KEY` is missing/invalid, `INTERNAL_CRON_SECRET` is still the dev default, or `CORS_ORIGINS` is empty. The GitHub Actions cron workflows call `/internal/jobs/nudge` and `/internal/jobs/warm` with `X-Cron-Secret`.

On PostgreSQL, the migrations enable row-level security on every application table without adding permissive policies, so Supabase's browser-facing anon/authenticated roles cannot read or write tables directly. Keep `DATABASE_URL` on the table-owner or service-role connection and never ship the service-role key to the frontend.

### Frontend (Vercel)

Import the repository with root directory `frontend`. `frontend/vercel.json` configures the Vite build, SPA rewrites for React Router deep links (including `/profile` and `/onboarding/swiggy`), security headers, and immutable asset caching.

Set these Vercel environment variables:

- `VITE_API_BASE_URL=https://<api-host>` (no trailing slash)
- `VITE_SITE_URL=https://<web-host>` (used for canonical URLs, Open Graph/Twitter images, `robots.txt`, and `sitemap.xml`; on Vercel the build falls back to `VERCEL_PROJECT_PRODUCTION_URL` if omitted)
- `VITE_CLERK_PUBLISHABLE_KEY=pk_...` (publishable key only; never put a Clerk secret in the frontend)
- Optional: `VITE_VAPID_PUBLIC_KEY`, `VITE_DEMO_MODE=0`

SEO is generated at build time: `sitemap.xml` lists the public `/welcome` landing page, `robots.txt` allows only the landing page and its assets while blocking the signed-in app, and the React `SeoManager` keeps per-route titles, descriptions, canonicals, and `noindex` robots meta in sync. The social preview image is `frontend/public/og-image.png`.

### Post-deploy checklist

1. Confirm `GET https://<api-host>/health` and `/ready` return `status=ok/ready`.
2. Sign in at `https://<web-host>/auth`, finish onboarding, then connect Swiggy. The callback returns to the same origin and Profile shows **Connected** plus a shortcut to tonight's picks.
3. Verify `/robots.txt`, `/sitemap.xml`, and `/og-image.png` on the frontend host; check view-source metadata and Lighthouse.
4. Keep `FOOD_PROVIDER=auto` (or `swiggy`) for live Swiggy access once MCP access is approved; linked accounts use live Swiggy and never fall back to mock data, while unlinked accounts continue on the mock catalog. Use `FOOD_PROVIDER=mock` only for a mock-only demo.

## Validation

```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests alembic

# Frontend
cd frontend
npm run lint
npm run typecheck
npm run test -- --run
npm run build
```

## Project documents

- [Business case & concept abstract (PDF)](MessMode_Abstract.pdf)
- [Tech stack & build plan](docs/plan/TECH_STACK_AND_BUILD_PLAN.md)
- [Abstract source](docs/abstract/build_report.py)
- [PDF build script](docs/abstract/build_pdf.py)

Repository: [omsudhamsh/messmode-swiggy](https://github.com/omsudhamsh/messmode-swiggy)
