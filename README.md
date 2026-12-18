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

The optional live provider uses these MCP tools:

- `get_addresses`
- `search_menu`
- `get_restaurant_menu` (when search results need menu details)
- `update_food_cart`
- `get_food_cart`
- `place_food_order` (only after the student confirms the order)
- `get_food_orders` (recovery after an ambiguous placement result)
- `track_food_order`

COD is the only payment method offered by this prototype. Order placement is not idempotent, so ambiguous provider errors are checked for an existing order rather than blindly placing a second one.

## Provider modes

- **Mock (default):** Uses a deterministic seeded catalog and does not call Swiggy. This is suitable for local development and demos without Swiggy access.
- **Swiggy:** Uses the Swiggy Food MCP server for users with an active Swiggy OAuth link. Unlinked users continue to use the mock provider.

Set `FOOD_PROVIDER=mock` or `FOOD_PROVIDER=swiggy` in the backend environment. The mock provider is generated demo data, not a replay of recorded live MCP responses.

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
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The backend uses local SQLite, development authentication, and the mock food provider by default. API docs are available at [http://localhost:8000/docs](http://localhost:8000/docs).

### Frontend

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

The Vite dev server prints the local URL when it starts. Backend and frontend settings are documented in [backend/.env.example](backend/.env.example) and [frontend/.env.example](frontend/.env.example). Keep real credentials in local environment files, not in source control. Clerk Google sign-in and live Swiggy access require their respective dashboard/OAuth configuration.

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
npm run build
```

## Project documents

- [Business case & concept abstract (PDF)](MessMode_Abstract.pdf)
- [Tech stack & build plan](docs/plan/TECH_STACK_AND_BUILD_PLAN.md)
- [Abstract source](docs/abstract/build_report.py)
- [PDF build script](docs/abstract/build_pdf.py)

Repository: [omsudhamsh/messmode-swiggy](https://github.com/omsudhamsh/messmode-swiggy)
