# Mess Mode — Tech Stack & 5-Day Build Plan

**Swiggy Food for Thought 2.0 · Prototype track (30%)**
Repo: `https://github.com/omsudhamsh/messmode-swiggy.git`
Team: 2 builders · CMRCET, Hyderabad
Window: **17–22 December 2026** (build 17–21, submit 22)
Companion: `MessMode_Abstract.pdf`

> **The one sentence:** Mess Mode is a campus PWA that reads the hostel mess menu, learns each student's dish-level dislikes, and 90 minutes before dinner service sends a single nudge — only when tonight's menu matches — with three affordable meals whose estimated cart totals fit ₹120 and can arrive before mess closes.

---

## 0. Decisions locked

| Layer | Decision | Why this, for this team |
|---|---|---|
| Web app | **Vite + React 19 + TypeScript** | Mobile-first SPA, no SSR need, fastest iteration in 5 days |
| Styling | **Tailwind CSS v4 + shadcn/ui + CSS tokens** | Reuse the abstract's cream/orange/forest identity without fighting a component library |
| Routing | **React Router 7** (declarative) | Simple nested routes, guards, and animated transitions |
| Data fetching | **TanStack Query v5** | Cache, retries, optimistic feedback, offline-friendly |
| Motion | **Motion (framer-motion)** | Page transitions, sheets, staggered cards, reduced-motion support |
| PWA | **vite-plugin-pwa** | Installable app, service worker, Web Push |
| API | **FastAPI + Python 3.12 + Pydantic v2** | Best free OCR/fuzzy/MCP tooling; auto OpenAPI; team already writes Python |
| ORM / DB | **SQLAlchemy 2 async + Alembic + Supabase Postgres** | Typed models, migrations, generous free tier |
| Auth | **Clerk Google OAuth** | Verified `.ac.in` / `.edu.in` primary address; legacy Supabase JWTs remain accepted during rollout |
| Storage | **Supabase Storage** | Menu photos, 1 GB free |
| API host | **Render free Web Service (Docker)** | One-click Docker deploy, 750 h/month free |
| Web host | **Vercel Hobby** | Static Vite deploy, HTTPS, free |
| Swiggy | **Food MCP server via official Python `mcp` SDK** | The competition explicitly rewards MCP usage |
| MCP fallback | **`MockFoodProvider` behind the same interface** | Demo never dies if access/token/network fails |
| OCR | **Gemini Flash free tier → RapidOCR fallback → manual review** | Structured JSON, low memory on Render, no GPU |
| Push | **Web Push (VAPID) + in-app inbox + Resend email fallback** | Free, no Firebase; email covers iOS gaps |
| Scheduler | **GitHub Actions cron 90 minutes before dinner + APScheduler locally** | Free, visible, manual dispatch for demo |
| CI | **GitHub Actions** | Ruff/pytest + ESLint/tsc/Vitest/build on every PR |
| Total cash cost | **₹0** | Every service has a usable free tier; no paid SMS |

**Deliberate exclusions:** Next.js (SSR adds no value here), a native app, a real payment flow, live delivery maps, WhatsApp integration, and a custom SMS OTP provider. All are stretch or post-submission.

---

## 1. The prototype in one page

### 1.1 Demo story (what the judges see)

1. **Aarav opens the PWA** at 5:28 PM. He has already picked Block A and six dishes he skips.
2. **At 5:30 PM** a single nudge lands, 90 minutes before the CMR demo's 7:00 PM dinner service: *"Tonight's mess has bitter gourd. Three cart totals under ₹120 can reach you before 7:30."*
3. **He taps it.** The Tonight screen explains *why*: bitter gourd is on the menu, and it is the second time this week. Three ranked cards show meal price and estimated all-in total: cheapest ₹99 / ₹109 total, fastest ₹109 / ₹119 total, best value ₹101 / ₹111 total — every ETA checked against mess close.
4. **He opens the ₹99 meal**, sees the restaurant, rating, item, fees and arrival time, and taps **Review order**. A confirm sheet shows the cart, address and Cash on Delivery. **Place order** builds and places the cart through Swiggy MCP.
5. **A one-tap feedback** ("Skipped mess / Ate mess") closes the loop and sharpens his profile.
6. **Cut to the rep view:** the rep's weekly menu photo is uploaded, OCR extracts the week, the rep corrects two lines, publishes — and tomorrow's matches update automatically.
7. **Cut to the admin funnel:** nudges sent → opened → meals viewed → orders → feedback, plus a live MCP call trace. This is the pilot scorecard in miniature.

Target length: **3–4 minutes**, one phone, no slides except a 5-second title card.

### 1.2 Scope: must / stretch / cut

| Must ship (demo-critical) | Stretch (only if Day 4 is green) | Cut (do not touch) |
|---|---|---|
| Google OAuth + local demo shortcut | Coupon application | UPI / online payments |
| Onboarding: college, hostel, dislikes, budget, diet, notifications | Multi-photo OCR batch | Live delivery map |
| Rep: photo upload → OCR → review → publish | Order tracking auto-refresh | Native iOS/Android apps |
| Weekly menu view + dislike badges | WhatsApp share card | Restaurant-side dashboard |
| Tonight verdict + match reason | Group order | Loyalty/Student Rewards sync |
| 3 ranked meals ≤ budget, ETA before close | Dark mode | Chat support |
| Meal sheet + cart confirm + COD order (real MCP or mock) | Referral code | Multi-campus admin |
| Feedback loop | Push analytics | Real-time rider chat |
| Nudge job + in-app inbox + Web Push | | |
| Admin funnel + MCP trace | | |
| Installable PWA, mobile polish | | |

### 1.3 Roles

| Role | Can do | How assigned |
|---|---|---|
| **Student** | Onboard, edit dislikes, see Tonight/menu, order, feedback | Default |
| **Rep** | Upload/review/publish their hostel's menu, see publish status | `users.role = 'rep'`, seeded or promoted by admin |
| **Admin** | View funnel, job runs, MCP traces; promote reps | `users.role = 'admin'`, allowlist by email |

### 1.4 Definition of done for the prototype

- A new judge can go **welcome → Google sign-in → college → onboarding → Tonight → meal → confirm → feedback** in under 3 minutes without a guide.
- The nudge is produced by a **real match** against a published menu (seed data is fine; hardcoded UI is not).
- At least one **real Swiggy MCP call** appears in the flow and in the trace (addresses → search → menu → cart). If access is not approved, the mock provider produces identical payloads and the trace is labelled `mock`.
- A rep can upload a menu photo and publish a corrected week in under 2 minutes.
- Works at 390×844, installable, no console errors, Lighthouse mobile ≥ 90 performance / 100 PWA installability.
- Demo video recorded, captioned, under 5 minutes, with a backup recording using the mock provider.

---

## 2. Stack rationale (the short version)

**Why Vite, not Next.js.** Every screen is authenticated, client-rendered, and fed by FastAPI. SSR, RSC and server actions would add a second server mental model for zero user-visible benefit. Vite builds in seconds, deploys as static files, and keeps the 2-person team fast.

**Why FastAPI, not Node.** The hard parts are OCR normalization, fuzzy dish matching, scheduling, and the MCP client — Python has the best free libraries for all four, and FastAPI generates the OpenAPI schema that keeps the frontend honest. One language for backend, one for frontend; the contract is the bridge.

**Why Supabase.** One free project gives Postgres, storage, and a dashboard. We use it as infrastructure, not as a second backend: the browser never queries tables directly; FastAPI holds the service-role key. Clerk handles Google OAuth; old Supabase JWTs are accepted only during the migration window.

**Why Render + Vercel.** Render runs the Dockerized API with a generous free allowance; Vercel serves the static PWA globally. Both deploy on push. The known Render cold start is handled by a GitHub Actions warm ping during the demo window, and by keeping the demo session warm before recording.

**Why Gemini + RapidOCR.** Menu photos are messy. Gemini Flash returns structured JSON with strong accuracy at zero cost and near-zero server memory; RapidOCR is the offline fallback if the API is unavailable. The rep review screen is the real safety net — OCR is allowed to be 80% because a human confirms before publish.

**What we are not building.** A general-purpose food agent. Mess Mode is a narrow, high-intent trigger: one menu, one profile, one decision 90 minutes before dinner. The narrowness is the product.

---

## 3. System architecture

### 3.1 Context

```mermaid
flowchart LR
  S[Student PWA] -->|HTTPS + Clerk JWT| API[FastAPI on Render]
  R[Campus rep] --> S
  API --> PG[(Supabase Postgres)]
  API --> ST[(Supabase Storage)]
  API --> AU[Clerk Backend API]
  API --> LEGACY[Supabase JWT during rollout]
  API --> MCP[Swiggy Food MCP]
  API --> OCR[Gemini Flash / RapidOCR]
  API --> PUSH[Web Push VAPID]
  API --> MAIL[Resend email]
  CRON[GitHub Actions 17:30 IST for 19:00 service] -->|signed POST| API
  V[Vercel static PWA] --> S
```

### 3.2 Containers

```mermaid
flowchart TB
  subgraph Browser
    PWA[React PWA]
    SW[Service Worker]
  end
  subgraph Vercel
    STATIC[Static build + CDN]
  end
  subgraph Render
    FASTAPI[FastAPI /v1]
    JOB[Nudge job endpoint]
  end
  subgraph Supabase
    PG[(Postgres)]
    STORAGE[(Storage)]
  end
  subgraph Clerk
    AUTH[Google OAuth + JWT]
  end
  subgraph Swiggy
    FOOD[Food MCP /food · 20 tools]
  end
  PWA --> FASTAPI
  PWA --> AUTH
  FASTAPI --> PG
  FASTAPI --> STORAGE
  FASTAPI --> AUTH
  FASTAPI --> FOOD
  FASTAPI --> PUSH
  FASTAPI --> MAIL
  CRON[GitHub Actions] --> JOB
  JOB --> PG
  JOB --> FOOD
  JOB --> PUSH
  JOB --> MAIL
```

### 3.3 Request lifecycle

1. PWA signs in with Google through Clerk; the SDK manages the session and refreshes short-lived JWTs.
2. Every API call sends `Authorization: Bearer <access_token>`.
3. FastAPI verifies Clerk JWTs against Clerk JWKS and asks Clerk's server API for the verified primary email and Google provider. `AUTH_MODE=dual` also accepts legacy Supabase JWTs during rollout.
4. FastAPI links provider subjects to existing internal user IDs, preserving profile and order records. New student accounts require a verified `.ac.in` or `.edu.in` address.
5. Student selects a college from the AICTE snapshot; selection is self-reported, not enrollment verification.
6. Route → service → SQLAlchemy → Postgres.
7. For recommendations/orders, the service calls the `FoodProvider` interface; the Swiggy implementation uses MCP, the mock implementation uses seeded JSON.
8. Responses are typed by Pydantic; `/openapi.json` is the source for generated frontend types.
9. Every MCP call is recorded in `mcp_calls` (tool, latency, status) for the admin trace.

### 3.4 Backend module map

```
backend/app/
├─ main.py                 # app factory, CORS, exception handlers, /health
├─ core/
│  ├─ config.py            # pydantic-settings, env validation
│  ├─ security.py          # JWT verification, role guards, Fernet
│  ├─ errors.py            # AppError + canonical error envelope
│  └─ logging.py           # structured logs, request_id
├─ db/
│  ├─ base.py              # DeclarativeBase, naming conventions
│  ├─ session.py           # async engine + session dependency
│  └─ models/              # one file per aggregate
├─ api/
│  ├─ deps.py              # current_user, db, pagination
│  ├─ v1/router.py
│  ├─ v1/routes/           # auth, me, hostels, dishes, menus, tonight,
│  │                       # orders, feedback, notifications, push,
│  │                       # integrations, rep, admin
│  └─ internal.py          # cron endpoints, secret header
├─ services/
│  ├─ matching.py          # rule engine (pure functions)
│  ├─ ranking.py           # cheapest/fastest/best-value (pure)
│  ├─ canonicalize.py      # rapidfuzz dish resolution
│  ├─ ocr.py               # Gemini → RapidOCR → raw lines
│  ├─ menu_ingest.py       # upload → parse → draft
│  ├─ nudges.py            # job orchestration
│  ├─ push.py              # pywebpush
│  ├─ email.py             # Resend
│  ├─ storage.py           # Supabase Storage
│  ├─ swiggy_oauth.py      # DCR + PKCE + token refresh
│  └─ orders.py            # intents, idempotency, MCP placement
├─ providers/
│  ├─ food/base.py         # FoodProvider protocol + DTOs
│  ├─ food/mock.py         # deterministic seeded catalog
│  └─ food/swiggy.py       # MCP client implementation
└─ workers/nudge_job.py    # runnable module for local/demo
```

### 3.5 Frontend module map

```
frontend/src/
├─ main.tsx
├─ App.tsx                 # providers + router
├─ router.tsx              # routes, guards, lazy screens
├─ api/
│  ├─ client.ts            # openapi-fetch + auth middleware
│  ├─ types.gen.ts         # generated from /openapi.json (do not edit)
│  └─ queries/             # useMe, useTonight, useMenu, useOrders...
├─ components/
│  ├─ ui/                  # button, card, sheet, input, otp, toast...
│  ├─ layout/              # AppShell, BottomNav, TopBar, Screen
│  └─ domain/              # VerdictCard, MealCard, DishChip...
├─ features/
│  ├─ auth/                # welcome, otp
│  ├─ onboarding/          # hostel, dislikes, budget, notifications, link
│  ├─ tonight/             # home, meal sheet, order confirm
│  ├─ menu/                # week grid
│  ├─ activity/            # orders + skips
│  ├─ profile/             # preferences, dislikes, privacy
│  ├─ rep/                 # upload, review, publish
│  ├─ admin/               # funnel, traces
│  └─ dev/                 # simulate nudge, reset demo (env-gated)
├─ lib/                    # supabase, push, format, analytics, motion
├─ styles/                 # tokens.css, globals.css
└─ sw.ts                   # service worker (push + caching)
```

### 3.6 Repository layout

```
messmode-swiggy/
├─ backend/                # FastAPI app, alembic, tests, Dockerfile
├─ frontend/               # Vite PWA, e2e, public icons
├─ docs/
│  ├─ abstract/            # report generator + PDF source
│  └─ plan/                # this document
├─ scripts/                # dev.ps1, seed.ps1, reset-demo.ps1
├─ .github/workflows/      # ci.yml, nudge.yml, warm.yml
├─ AGENTS.md               # OpenCode project rules
├─ README.md               # setup, run, deploy, demo
└─ .gitignore
```

### 3.7 Environments

| Env | Web | API | DB/Auth | Provider |
|---|---|---|---|---|
| Local | `localhost:5173` | `localhost:8000` | Supabase dev project | `auto`: live MCP for linked users, mock for unlinked |
| Demo/Prod | `messmode.vercel.app` | `messmode-api.onrender.com` | Supabase prod project | `auto`/`swiggy`: live MCP for linked users, mock for unlinked; `mock` forces demo |

Config is environment-driven: `FOOD_PROVIDER=auto|mock|swiggy`, `VITE_DEMO_MODE=1|0`. No code forks.

---

## 4. Data model

### 4.1 ERD

```mermaid
erDiagram
  HOSTELS ||--o{ USERS : houses
  HOSTELS ||--o{ MENUS : publishes
  USERS ||--o{ USER_DISLIKES : has
  DISHES ||--o{ USER_DISLIKES : disliked
  MENUS ||--o{ MENU_ITEMS : contains
  DISHES ||--o{ MENU_ITEMS : canonical
  USERS ||--o{ NUDGES : receives
  MENUS ||--o{ NUDGES : triggers
  NUDGES ||--o{ RECOMMENDATIONS : offers
  NUDGES ||--o{ ORDERS : converts
  RECOMMENDATIONS ||--o{ ORDERS : chosen
  RECOMMENDATIONS ||--o{ ORDER_INTENTS : prepares
  ORDER_INTENTS ||--o| ORDERS : places
  USERS ||--o{ ORDER_INTENTS : opens
  USERS ||--o{ FEEDBACK : gives
  USERS ||--o{ PUSH_SUBSCRIPTIONS : registers
  USERS ||--o{ SWIGGY_LINKS : links
  USERS ||--o{ EVENTS : emits
  USERS ||--o{ MCP_CALLS : traces
```

### 4.2 Tables

| Table | Key columns | Constraints / indexes |
|---|---|---|
| `hostels` | `id`, `campus`, `name`, `mess_close_time`, `timezone` | unique `(campus, name)`; students can register their hostel for any directory college, with one persisted close-time assignment |
| `users` | `id` (Supabase uid), `email`, `display_name`, `hostel_id`, `diet`, `max_price`, `avoid_repeats`, `notify_opt_in`, `role`, `pilot_cohort`, `onboarded_at` | idx `hostel_id`, `role`, `pilot_cohort` |
| `dishes` | `id`, `canonical_name`, `aliases text[]`, `category`, `is_default_trigger` | unique `canonical_name` |
| `user_dislikes` | `user_id`, `dish_id`, `weight`, `source` | PK `(user_id, dish_id)` |
| `menus` | `id`, `hostel_id`, `week_start`, `status`, `photo_paths text[]`, `created_by`, `published_at` | unique `(hostel_id, week_start)` |
| `menu_items` | `id`, `menu_id`, `service_date`, `meal_slot`, `dish_id`, `raw_text`, `confidence`, `position` | idx `(menu_id, service_date, meal_slot)` |
| `nudges` | `id`, `user_id`, nullable `menu_id`, `service_date`, `meal_slot`, `trigger_type`, `trigger_dish_ids uuid[]`, `status`, `channel`, `title`, `body`, `sent_at`, `opened_at` | `menu_id` is null only for draft live-browse context without a published campus menu; unique `(user_id, service_date, meal_slot)`; idx `(status, service_date)` |
| `recommendations` | `id`, `nudge_id`, `provider`, `restaurant_id`, `restaurant_name`, `item_id`, `item_name`, `price`, `eta_min`, `rating`, `rank_label`, `deep_link`, `payload jsonb`, `expires_at` | idx `nudge_id` |
| `order_intents` | `id`, `user_id`, `recommendation_id`, `cart_snapshot jsonb`, `status`, `provider`, `expires_at` | idx `user_id`; expires in 10 min |
| `orders` | `id`, `user_id`, `intent_id`, `provider`, `provider_order_id`, `status`, `total`, `payment_method`, `placed_at`, `raw jsonb` | idx `(user_id, placed_at)` |
| `feedback` | `id`, `user_id`, `nudge_id`, `response`, `reason` | unique `(user_id, nudge_id)` |
| `push_subscriptions` | `id`, `user_id`, `endpoint`, `p256dh`, `auth`, `user_agent` | unique `endpoint` |
| `swiggy_links` | `id`, `user_id`, `swiggy_user_id`, `access_token_enc`, `refresh_token_enc`, `expires_at`, `scope`, `status` | unique `user_id` |
| `oauth_states` | `state` PK, `user_id`, `verifier_enc`, `return_to`, `expires_at` | short-lived (10 min) |
| `mcp_calls` | `id`, `user_id`, `tool`, `status`, `latency_ms`, `error_code`, `request_id` | idx `(tool, created_at)` |
| `events` | `id bigserial`, `user_id`, `name`, `props jsonb`, `created_at` | idx `(name, created_at)` |
| `job_runs` | `id`, `job`, `started_at`, `finished_at`, `status`, `stats jsonb` | idx `(job, started_at)` |

### 4.3 Seed data (deterministic)

- **Campus:** `CMRCET, Hyderabad`; **hostel:** `Block A`; mess close `19:30` IST.
- **Dishes:** ~28 canonical dishes with Telugu/Hindi aliases (`karela`, `beerakaya`, `sorakaya`, `kaddu`, `mixed veg`, `sambar`, `dal`, `egg curry`, `veg pulao`, `lemon rice`, `curd rice`, `chapati`, `paneer`, `chicken curry`, `fried rice`, `manchurian`, `kathi roll`, `mini thali`, `biryani`, `idli`, `dosa`, `upma`, `poha`, `paratha`, `rajma`, `chole`).
- **Week menu:** 7 days, lunch + dinner; two deliberate trigger nights:
  - **Tuesday dinner:** bitter gourd fry, ridge gourd curry, dal, rice, chapati.
  - **Thursday dinner:** gourd & pumpkin curry, mixed veg, sambar, rice.
  - Plus a repeated dish on Wednesday/Friday to test the repetition rule.
- **Demo user:** `aarav@cmrcet.demo`, dislikes bitter gourd, ridge gourd, gourd & pumpkin, mixed veg, plain dal, egg curry; budget ₹120; veg; avoid repeats on.
- **50 seeded students** for funnel counts; only 2 have real login shortcuts (demo user + rep). 15% are assigned `pilot_cohort = 'holdout'` deterministically; the demo user is `treated`.
- **Mock catalog:** 6 restaurants × 3–5 meals each, prices ₹79–₹180, ETAs 12–38 min, ratings 3.9–4.6, all within 6 km.

---

## 5. API contract

### 5.1 Conventions

- Base path `/v1`; JSON only; ISO-8601 dates; money in integer rupees.
- Auth: `Authorization: Bearer <supabase_access_token>` except `/health`, `/internal/*`, and the Swiggy OAuth callback.
- Internal cron: `X-Cron-Secret: <INTERNAL_CRON_SECRET>`.
- Idempotency: `POST /v1/orders/confirm` takes an `intent_id`; repeating it returns the existing order.
- Pagination: `?limit=&cursor=` for lists that can grow (orders, notifications, admin events).
- Error envelope:
```json
{ "error": { "code": "MENU_NOT_PUBLISHED", "message": "Tonight's menu is not published yet.", "retryable": false } }
```
- Canonical codes: `UNAUTHENTICATED`, `FORBIDDEN`, `NOT_FOUND`, `VALIDATION_ERROR`, `MENU_NOT_PUBLISHED`, `NO_MATCH`, `NO_RECOMMENDATIONS`, `SWIGGY_NOT_LINKED`, `SWIGGY_AUTH_EXPIRED`, `MCP_TIMEOUT`, `MCP_UPSTREAM`, `ORDER_ALREADY_PLACED`, `CART_CAP_EXCEEDED`, `RATE_LIMITED`.

### 5.2 Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | — | Liveness + build SHA |
| POST | `/v1/auth/bootstrap` | user | Upsert local user, return profile + onboarding state |
| GET | `/v1/me` | user | Profile, preferences, roles |
| PATCH | `/v1/me` | user | Name, hostel, diet, budget, avoid-repeats, notify opt-in |
| DELETE | `/v1/me` | user | Delete account + cascade (privacy) |
| GET | `/v1/hostels` | user | Hostel picker |
| POST | `/v1/hostels` | user | Register/reuse a hostel under the selected college and persist its assigned closing time |
| GET | `/v1/dishes?q=` | user | Canonical dish search |
| GET | `/v1/me/dislikes` | user | Current dislike set |
| PUT | `/v1/me/dislikes` | user | Replace dislike set (bulk) |
| GET | `/v1/menus/current?hostel_id=` | user | Current week, all slots |
| GET | `/v1/tonight` | user | Verdict, trigger, 3 recommendations |
| POST | `/v1/orders/prepare` | user | Build cart via provider, return intent + totals |
| POST | `/v1/orders/confirm` | user | Place order (COD), idempotent |
| GET | `/v1/orders/:id` | user | Status + ETA |
| GET | `/v1/orders` | user | Order history |
| POST | `/v1/feedback` | user | `ate_mess` / `skipped` / `ordered` + reason |
| GET | `/v1/notifications` | user | In-app inbox |
| POST | `/v1/notifications/:id/read` | user | Mark read |
| POST | `/v1/push/subscribe` | user | Store subscription |
| DELETE | `/v1/push/subscribe` | user | Remove subscription |
| GET | `/v1/integrations/swiggy/start` | user | Begin OAuth (PKCE + DCR), redirect |
| GET | `/v1/integrations/swiggy/callback` | — | Exchange code, store encrypted tokens |
| DELETE | `/v1/integrations/swiggy` | user | Unlink + revoke locally |
| POST | `/v1/rep/menus` | rep | Upload 1–7 photos, start OCR |
| GET | `/v1/rep/menus/:id` | rep | Draft with parsed items + confidence |
| PUT | `/v1/rep/menus/:id` | rep | Replace draft items after review |
| POST | `/v1/rep/menus/:id/publish` | rep | Validate + publish |
| GET | `/v1/admin/funnel?days=30` | admin | Counts + conversion by stage |
| GET | `/v1/admin/mcp-calls?limit=50` | admin | Recent MCP trace |
| GET | `/v1/admin/job-runs` | admin | Nudge job history |
| POST | `/internal/jobs/nudge` | secret | Run the 90-minute pre-dinner job (`?date=&slot=`) |
| POST | `/internal/jobs/warm` | secret | Keep Render warm |

### 5.3 Key payloads

**`GET /v1/tonight`**
```json
{
  "date": "2026-12-18",
  "meal_slot": "dinner",
  "mess_close_at": "19:30",
  "menu_published": true,
  "verdict": "skip",
  "trigger": {
    "type": "dislike",
    "dishes": [{ "id": "d_01", "name": "Bitter gourd fry" }],
    "reason": "Bitter gourd is on tonight's menu"
  },
  "recommendations": [
    {
      "id": "r_01",
      "rank": "cheapest",
      "restaurant": "Sri Sai Tiffins",
      "item": "Fried Rice + Manchurian",
      "price": 99,
      "eta_min": 22,
      "rating": 4.2,
      "arrives_by": "19:05",
      "provider": "swiggy"
    }
  ],
  "feedback_prompt": false
}
```

**`POST /v1/orders/prepare`** → `{ "intent_id", "cart": { "restaurant", "items", "item_total", "delivery_fee", "taxes", "to_pay", "eta_min", "address_label" }, "expires_at" }`

**`POST /v1/orders/confirm`** → `{ "order_id", "status": "placed", "provider_order_id", "eta_text" }`

**`PUT /v1/rep/menus/:id`**
```json
{
  "days": [
    {
      "date": "2026-12-18",
      "meals": [
        { "slot": "dinner", "items": [{ "raw_text": "Bitter gourd fry", "dish_id": "d_01" }] }
      ]
    }
  ]
}
```

### 5.4 Contract discipline

- FastAPI exposes `/openapi.json`.
- `pnpm gen:api` runs `openapi-typescript http://localhost:8000/openapi.json -o src/api/types.gen.ts`.
- `openapi-fetch` gives typed paths, params, bodies and responses.
- CI fails if `types.gen.ts` is stale (regenerate + `git diff --exit-code`).
- Backend changes that break the contract require a frontend PR in the same day.

---

## 6. Core flows

### 6.1 Onboarding

```mermaid
sequenceDiagram
  participant U as Student
  participant P as PWA
  participant A as Clerk
  participant F as FastAPI
  U->>P: Open app
  P->>A: Google OAuth redirect
  A-->>P: Verified session JWT
  P->>F: POST /v1/auth/bootstrap
  F->>A: Verify primary email and Google provider
  F-->>P: Profile + college-selection step
  U->>P: College, hostel, dislikes, budget, diet, notifications
  P->>F: PATCH /v1/me + PUT /v1/me/dislikes
  F-->>P: onboarded = true
  P->>U: Tonight
```

Acceptance: every student must select a hostel, including when their college has no configured hostel; students can register the real hostel name for any directory college and its assigned close time stays stable. Reloading mid-onboarding resumes at the right step; dislikes require ≥3; notification permission is requested only after the explainer. Live Swiggy browse remains available for linked students when no campus menu is published; no mock option is presented as live.

### 6.2 Weekly menu ingestion (rep)

```mermaid
sequenceDiagram
  participant R as Rep
  participant P as PWA
  participant F as FastAPI
  participant S as Supabase Storage
  participant O as Gemini/RapidOCR
  R->>P: Photograph menu board (1–7 images)
  P->>F: POST /v1/rep/menus (multipart)
  F->>S: Store compressed images
  F->>O: Extract structured week
  O-->>F: Days, slots, raw dish lines
  F->>F: Canonicalize (rapidfuzz)
  F-->>P: Draft + confidence flags
  R->>P: Correct lines, map dishes, publish
  P->>F: PUT draft + POST publish
  F-->>P: Published; Tonight cache invalidated
```

Acceptance: OCR failure never blocks the demo — the rep can type the week manually. Publishing requires every dinner slot in the selected range to have at least one item; unmatched lines are highlighted.

### 6.3 90-minute pre-dinner nudge job

```mermaid
sequenceDiagram
  participant C as GitHub Actions
  participant F as FastAPI
  participant DB as Postgres
  participant M as FoodProvider
  participant P as Web Push
  participant E as Resend
  C->>F: POST /internal/jobs/nudge (17:30 IST for 19:00 service)
  F->>DB: advisory lock + published menu
  loop each eligible student
    F->>F: match dislikes + repetition
    alt no match
      F->>DB: log nudge_skipped
    else match
      F->>M: recommendations (cache 10 min)
      M-->>F: 3 meals ≤ budget, ETA before close
      F->>DB: insert nudge + recommendations
      F->>P: push (if subscribed)
      F->>E: email fallback (if no push)
      F->>DB: in-app notification
    end
  end
  F->>DB: job_runs stats
```

Acceptance: running the endpoint twice for the same date/slot creates no duplicate nudges (unique constraint + advisory lock); a user with no match receives nothing; a user with notifications off gets only the in-app record.

### 6.4 Recommendation → order

```mermaid
sequenceDiagram
  participant U as Student
  participant P as PWA
  participant F as FastAPI
  participant M as Swiggy MCP
  U->>P: Tap nudge / meal
  P->>F: GET /v1/tonight
  F->>M: get_addresses → search_menu → get_restaurant_menu
  M-->>F: Candidates + prices + ETA
  F->>F: rank cheapest / fastest / best value
  F-->>P: 3 recommendations + reason
  U->>P: Review order
  P->>F: POST /v1/orders/prepare
  F->>M: update_food_cart + get_food_cart
  M-->>F: Cart totals + ETA
  F-->>P: Intent + confirm sheet
  U->>P: Place order (COD)
  P->>F: POST /v1/orders/confirm
  F->>M: place_food_order
  M-->>F: orderId
  F-->>P: Placed + track link
```

Acceptance: the confirm sheet always shows item, total, address, payment method and ETA before placement; a failed 5xx never double-places (check `get_food_orders` first); a 401 triggers refresh, then re-auth.

**Copy note:** “Order in one tap” means one tap from the nudge to a **confirm-ready cart**. Placement always keeps an explicit confirmation sheet — Swiggy's own MCP guidance requires confirming the cart and total before `place_food_order`, and it protects against accidental COD orders during the demo.

### 6.5 Feedback loop

- After 7:45 PM, Tonight shows **"Did you skip?"** → `skipped` / `ate_mess` / `ordered` / `other`.
- `skipped` adds a small weight to the trigger dishes (max +0.5) and records the reason.
- `ate_mess` reduces the weight by 0.25 (never below 0) for the trigger dishes — the profile learns that this dish was tolerated.
- `ordered` links the order and marks the nudge converted.
- Feedback is optional, one tap, never blocking.

---

## 7. Swiggy MCP integration (the 30% differentiator)

### 7.1 Verified facts (Dec 2026)

- **Server:** Food at `https://mcp.swiggy.com/food`; 20 tools across discover, cart, payment, order, track, support.
- **Auth:** OAuth 2.1 + PKCE; Dynamic Client Registration; consent is **phone + OTP in the browser**; access token 5 days, refresh token 30 days (rotating); 401 / JSON-RPC `-32001` on expiry.
- **Transport:** Streamable HTTP, JSON-RPC; use the official Python `mcp` SDK (`streamablehttp_client` + `ClientSession`).
- **Access:** localhost development is self-serve; **production is invite-reviewed**. Apply at `/builders/access/` with exact redirect URIs, the `food` server, expected volume, and a demo video. Staging access comes first.
- **Order cap:** ₹1000 per Builders Club order (we are far below at ≤ ₹120).
- **Payment:** COD is the simplest path; UPI requires polling `check_payment_status` and `confirm_order`.
- **Critical:** `place_food_order` is **not idempotent**. On a 5xx, call `get_food_orders` before retrying.
- **Tool sequence:** `get_addresses` → `search_menu` / `search_restaurants` → `get_restaurant_menu` → `update_food_cart` → `get_food_cart` → `place_food_order` → `track_food_order`.

### 7.2 Account linking flow

1. Student taps **Connect Swiggy** in onboarding/profile.
2. `GET /v1/integrations/swiggy/start?return_to=/profile`:
   - register a client via DCR (`POST /auth/register`) once per environment, cache `client_id`;
   - generate `state`, PKCE verifier/challenge;
   - store `oauth_states` (state, user_id, verifier encrypted, return_to, 10 min);
   - redirect to `https://mcp.swiggy.com/auth/authorize?...&scope=mcp:tools`.
3. Student completes phone + OTP consent in the browser.
4. Swiggy redirects to `https://<api>/v1/integrations/swiggy/callback?code=&state=`.
5. Backend validates state, exchanges code at `/auth/token`, encrypts tokens with Fernet, upserts `swiggy_links`, redirects to the PWA.
6. Any MCP 401 → refresh with the rotating refresh token; if refresh fails, mark `status='expired'` and prompt re-link.

**Demo safety:** if OAuth is unavailable or the token expires during recording, `FOOD_PROVIDER=mock` returns identical DTOs and the UI labels the source as `demo menu`. The rest of the journey is unchanged. In `auto`/`swiggy` mode, linked users stay on live Swiggy even when it fails: Tonight shows an honest empty state with the error note instead of mock meals.

### 7.3 Tool mapping

The adapter checks `tools/list` on each authenticated MCP session and calls only capabilities the server advertises. Missing required tools produce an explicit integration error; optional discovery failures do not cause mock data to be substituted for a linked user.

| Mess Mode need | MCP tool(s) | Notes |
|---|---|---|
| Resolve hostel address | `get_addresses` | Prefer `resolution.defaultAddressId` / `Home`; never store raw coordinates |
| Find candidate meals | `search_restaurants` + `search_menu` | Join on restaurant id; `search_restaurants` supplies open status/ETA/rating, `search_menu` supplies `menu_item_id` |
| Confirm item, price, stock | `update_food_cart` quote + `get_restaurant_menu` fallback | Quote each candidate via a real cart and read `pricing.to_pay`; drop closed/out-of-stock items |
| Build the cart | `update_food_cart` | `cartItems: [{menu_item_id, quantity, variants?}]`; one restaurant per cart; changing restaurant flushes |
| Read totals / fees / ETA | `get_food_cart` | Show `item_total`, `delivery_charge`, `taxes_and_charges`, `to_pay` before confirmation |
| Clear quote cart | `flush_food_cart` | Used after quoting candidates so the user's cart stays empty |
| Payment options | `get_payment_options` | Confirm COD availability and use its method id |
| Optional discount | `fetch_food_coupons` + `apply_food_coupon` | COD-valid only; stretch |
| Place order | `place_food_order` | Only `addressId`, `paymentMethod`, optional `noteToRestaurant`; never invent cart/restaurant args |
| Track | `track_food_order` | Poll no faster than 10 s |
| Idempotency check | `get_food_orders` | `{addressId, activeOnly: true}`; match restaurant + cart total before retrying a 5xx |
| Error reporting | `report_error` | Admin-only, optional |

### 7.4 Provider interface

```python
class FoodProvider(Protocol):
    async def addresses(self, user: User) -> list[Address]: ...
    async def search_meals(self, user: User, query: MealQuery) -> list[MealCandidate]: ...
    async def build_cart(self, user: User, candidate: MealCandidate) -> Cart: ...
    async def place_order(self, user: User, cart: Cart, payment: PaymentMethod) -> PlacedOrder: ...
    async def order_status(self, user: User, order_id: str) -> OrderStatus: ...
```

- `SwiggyFoodProvider` implements this with MCP + token refresh + `mcp_calls` logging.
- `MockFoodProvider` implements it from `backend/app/providers/food/mock_catalog.json`.
- Selection: per user — `auto`/`swiggy`: linked → live Swiggy, unlinked → mock; `mock` forces the seeded catalog. Linked users never fall back to mock on provider failure.
- Tests run against the mock; one manual smoke test runs against staging.

### 7.5 Failure matrix

| Failure | Detection | UX | Recovery |
|---|---|---|---|
| Not linked | no `swiggy_links` row | "Connect Swiggy to order" CTA | Link flow; mock remains for browsing |
| Token expired | 401 / `-32001` | Silent refresh; if fail, re-link card | Rotate refresh token |
| MCP timeout | `httpx` timeout 6 s | "Swiggy is slow — try again" + retry | Exponential backoff, 2 retries |
| Restaurant closed | `availabilityStatus != OPEN` | Drop candidate, re-rank | Re-search |
| Item out of stock | `inStock = false` | Drop candidate, re-rank | Re-search |
| Price changed | cart total ≠ quote | Show delta, ask to confirm | Rebuild intent |
| Min order not met | MCP error | Suggest add-on or another meal | Re-rank |
| 5xx on place | HTTP 5xx | "Checking your order…" | `get_food_orders` before retry |
| ₹1000 cap | cart total > 1000 | Block + explain | Never reachable at ₹120 |
| No address | empty `get_addresses` | Address setup sheet | `create_address` or ask student |

### 7.6 Access checklist (Day 0)

- [ ] Apply at `https://mcp.swiggy.com/builders/access/` with: integration name "Mess Mode", org "CMRCET", redirect `http://localhost:8000/v1/integrations/swiggy/callback` + the Render callback, server `food`, scopes `mcp:tools`, volume "50 students / 30 days", use case, demo video (record a 60-second localhost flow first).
- [ ] Test DCR + PKCE on localhost with a personal Swiggy account.
- [ ] Record the first successful `get_addresses` + `search_menu` call.
- [ ] Keep the mock provider green in CI so access delays never block the build.
- [ ] Email `builders@swiggy.in` if the production redirect URI needs allowlisting.

### 7.7 Demo evidence

- A small **"via Swiggy MCP"** badge on meal cards and the confirm sheet.
- An **MCP trace** drawer in admin: tool, latency, status, timestamp for the last order. This is the clearest proof for judges that the integration is real.
- The demo video narration explicitly says: *"Address, menu, cart and order are live Swiggy MCP calls; the mock provider is only a fallback."*

---

## 8. Frontend: structure, navigation, components, transitions

### 8.1 Route map

```
Public
  /welcome
  /auth
Onboarding (guarded by profile.onboarded)
  /onboarding/hostel
  /onboarding/dislikes
  /onboarding/budget
  /onboarding/notifications
  /onboarding/swiggy        (optional)
App shell (bottom nav, guarded)
  /                         Tonight
  /menu                     This week
  /activity                 Orders + skips
  /profile
  /notifications
  /meal/:recommendationId   (sheet over Tonight)
  /order/:orderId
Rep (role)
  /rep
  /rep/upload
  /rep/menus/:menuId
Admin (role)
  /admin
Dev (env-gated)
  /dev
```

```mermaid
flowchart LR
  W[Welcome] --> A[Auth]
  A --> H[Hostel]
  H --> D[Dislikes]
  D --> B[Budget + diet]
  B --> N[Notifications]
  N --> S[Swiggy link / skip]
  S --> T[Tonight]
  T --> M[Menu]
  T --> AC[Activity]
  T --> P[Profile]
  P --> R[Rep dashboard]
  R --> RU[Upload]
  RU --> RR[Review]
  RR --> RP[Publish]
  P --> AD[Admin]
```

### 8.2 Screen specs

| Screen | Purpose | Key elements | States to build |
|---|---|---|---|
| **Welcome** | Explain the deal in 5 seconds | Wordmark, tagline, 3 proof chips (72%, 66%, 56%), CTA | Default |
| **Auth** | Frictionless entry | Email field, 6-digit OTP, resend timer, "demo login" (dev only) | Sending, invalid code, rate-limited |
| **Hostel** | Bind menu + close time | Searchable list, CMRCET Block A default, mess-close note | Loading, empty |
| **Dislikes** | Build the trigger profile | Category tabs, dish chips, selected count, "top triggers" suggestions, min 3 | Saving, error, no results |
| **Budget + diet** | Set the ceiling | ₹80–₹200 slider (default 120), Veg/Non-veg/Any, avoid-repeats toggle | Default |
| **Notifications** | Earn permission | 90-minute pre-dinner explainer, "only on match" promise, enable CTA, "Not now" | Granted, denied, unsupported |
| **Swiggy link** | Enable real ordering | Benefits, connect CTA, "use demo menu" | Linking, linked, expired |
| **Tonight** | The decision | Countdown, verdict card, trigger chips, 3 meal cards, feedback, inbox link | Menu missing, no match, no recommendations, offline, loading skeleton |
| **Meal sheet** | Justify the choice | Restaurant, item, price, rating, ETA vs close, fees, "Review order" | Loading cart, closed, price change |
| **Order confirm** | Safe placement | Cart summary, address, COD, total, place CTA, "not now" | Placing, placed, failed, already placed |
| **Menu** | Transparency | Week strip, lunch/dinner tabs, dish rows, dislike badges, rep CTA | Draft, published, empty |
| **Activity** | History | Orders / skips tabs, status pills, empty state | Loading, empty |
| **Profile** | Control | Identity, hostel, budget, diet, dislikes editor, notifications, Swiggy status, privacy, sign out, role links | Saved toast, unlink confirm |
| **Notifications** | Inbox | Nudge rows, read/unread, deep link to Tonight | Empty |
| **Rep dashboard** | Weekly rhythm | This week's status, upload CTA, last publish | No menu, draft, published |
| **Rep upload** | Capture | Camera/file, multi-photo preview, compression, submit | Uploading, OCR processing |
| **Rep review** | Correct | Day/slot table, confidence flags, dish search, add/remove, publish checklist | Parsing, error, validation |
| **Admin** | Proof | Funnel counts, conversion, MCP trace, job runs | Loading, empty |
| **Dev** | Demo control | Simulate pre-dinner nudge, reset seed, switch role | Env-gated only |

### 8.3 Component inventory

| Group | Components |
|---|---|
| **Layout** | `AppShell`, `BottomNav`, `TopBar`, `Screen`, `SafeArea`, `PageTransition` |
| **Primitives** | `Button`, `IconButton`, `Card`, `Chip`, `Badge`, `Input`, `OtpInput`, `Switch`, `Slider`, `Sheet`, `Dialog`, `Toast`, `Skeleton`, `ProgressDots` |
| **Feedback** | `EmptyState`, `ErrorState`, `OfflineBanner`, `LoadingCard`, `SuccessCheck` |
| **Domain** | `VerdictCard`, `CountdownPill`, `TriggerChip`, `MealCard`, `PriceTag`, `EtaBadge`, `RankBadge`, `MealSheet`, `OrderConfirmSheet`, `OrderStatusPill`, `DishChip`, `DislikeGrid`, `MenuDayStrip`, `MenuItemRow`, `NudgePreview`, `FeedbackBar`, `NotificationRow`, `SwiggyLinkCard`, `BudgetPicker`, `HostelPicker`, `RepUploader`, `OcrReviewTable`, `PublishChecklist`, `FunnelStat`, `McpTraceRow` |

Rules: every domain component is presentational; data comes from a feature hook. No component fetches directly. Skeletons match final dimensions to avoid layout shift.

### 8.4 Design tokens

```css
:root {
  --cream: #FAF4EA;
  --surface: #FFFDF9;
  --ink: #17120E;
  --ink-2: #4A4038;
  --muted: #8A7D70;
  --line: #E7DACA;
  --orange: #EE5A12;
  --orange-soft: #FDE7DA;
  --forest: #1F5C49;
  --gold: #E9B949;
  --sand: #D9C7B2;
  --radius-card: 20px;
  --radius-control: 14px;
  --shadow-soft: 0 12px 32px rgba(23, 18, 14, .08);
}
```

- **Display:** Archivo 600–800 (free, cross-platform; preserves the abstract's DIN-like feel without Bahnschrift's Windows dependency).
- **Body:** Inter 400–600.
- **Accent italic:** Instrument Serif italic (quotes, verdict asides).
- **Micro-labels:** JetBrains Mono 500, uppercase, 0.12em tracking.
- **Scale:** 28 / 22 / 17 / 15 / 13 / 11 px; line-height 1.1–1.5.
- **Spacing:** 4 px base; 20 px screen padding; 16 px card padding; 12 px gaps.
- **Tap targets:** ≥ 44 px; focus ring 2 px orange; contrast ≥ 4.5:1.

### 8.5 Motion & transitions

| Interaction | Motion | Duration / easing |
|---|---|---|
| Onboarding step | Slide 24 px + fade | 240 ms, `cubic-bezier(.32,.72,0,1)` |
| Tab switch | Crossfade + 4 px lift | 140 ms, ease-out |
| Push screen | Slide from right, shell stays | 220 ms, standard |
| Meal sheet | Spring up, drag to dismiss | stiffness 420, damping 38 |
| Verdict entrance | Scale .98→1 + fade | 300 ms, ease-out |
| Meal cards | Stagger 50 ms, translateY 12→0 | 260 ms each |
| Nudge banner | Slide down + bell pulse | 320 ms spring |
| Countdown | Tabular numbers, no reflow | 1 s tick |
| Success check | SVG stroke draw | 400 ms |
| Reduced motion | Opacity only, no transforms | 120 ms |

Rules: never animate layout properties; use transform/opacity; no parallax; no confetti on order success (restrained, campus-appropriate). Respect `prefers-reduced-motion`.

### 8.6 PWA, push, offline

- Manifest: name "Mess Mode", short_name "Mess Mode", `display: standalone`, `theme_color: #FAF4EA`, `background_color: #FAF4EA`, `start_url: /`, 192/512 icons + maskable.
- Service worker (`injectManifest`): precache app shell/fonts/icons; network-first for `/v1`; cache-first for images; offline fallback to last Tonight payload in IndexedDB (via TanStack Query persister).
- Push: `push` event → `showNotification` with title/body/icon/tag `nudge-{date}`; click → `/?nudge={id}`; `notificationclick` focuses an existing tab.
- Permission: ask only after the explainer screen; if denied, keep the in-app inbox and email fallback; never re-prompt aggressively.
- Install: custom "Add to home screen" hint after the second visit, dismissible.
- iOS: push requires iOS 16.4+ and an installed PWA; demo on Android/Chrome, keep email as the fallback.

### 8.7 Accessibility & performance budgets

- WCAG 2.1 AA: labels on all inputs, `aria-live` for nudge/order status, visible focus, no color-only meaning, 44 px targets.
- Screen reader order matches visual order; the verdict card has a text alternative for the countdown.
- LCP < 2.5 s on 4G; initial JS < 250 KB gzip; route chunks < 80 KB; fonts subset woff2 with `font-display: swap`.
- Lighthouse mobile: performance ≥ 90, accessibility ≥ 95, PWA installable.
- No horizontal scroll at 320 px; test 360, 390, 430, and desktop 1280.

---

## 9. Backend: rules, ranking, OCR, jobs, security

### 9.1 Matching engine

```python
def match(user, menu_day, week_counts) -> Match | None:
    triggers = []
    for item in menu_day.dinner_items:
        if item.dish_id in user.dislike_ids:
            triggers.append(Trigger("dislike", item))
    if user.avoid_repeats:
        for item in menu_day.dinner_items:
            if week_counts[item.dish_id] >= 2:
                triggers.append(Trigger("repeat", item))
    triggers = dedupe_by_dish(triggers, priority=["dislike", "repeat"])
    return Match(triggers) if triggers else None
```

- Only **published** menus count.
- Only the **dinner** slot triggers in v1 (survey is dinner-led); lunch is a stretch.
- Max two trigger chips in the UI; the rest are summarized ("+1 more").
- Repetition counts the current week including today, across dinner slots.
- No match → no nudge, but the student can still open the app and see the menu.

### 9.2 Ranking

```python
eligible = [
  m for m in candidates
  if m.estimated_total is not None
  and m.estimated_total <= user.max_price
  and m.eta_min <= minutes_until_close - 10
  and diet_ok(m, user.diet)
]
cheapest   = min(eligible, key=lambda m: m.estimated_total)
fastest    = min(eligible, key=lambda m: m.eta_min)
best_value = max(eligible, key=lambda m: (
    0.45 * norm(m.rating) +
    0.35 * (1 - m.estimated_total / user.max_price) +
    0.20 * (1 - m.eta_min / window_minutes)
))
```

- Dedupe by `(restaurant_id, item_id)`; prefer distinct restaurants.
- The ₹120 ceiling is all-in: meal, delivery and taxes. Never relax it; exclude options without a verifiable total.
- Send a nudge only when three ranked options fit the cap and can arrive before mess close.
- If no options fit, keep the Tonight explanation and do not send a nudge.
- `arrives_by = now + eta`; compare against `hostel.mess_close_time - 10 min`.
- Cache recommendations per `(hostel, date, slot, budget_bucket, diet)` for 10 minutes; address-specific cart is always fresh.

### 9.3 OCR pipeline

1. **Upload:** 1–7 images, ≤ 8 MB each; compress to max 1600 px, JPEG q80; store at `menus/{hostel_id}/{week_start}/{uuid}.jpg`.
2. **Extract:** Gemini Flash with a strict JSON response schema:
```json
{"days":[{"date":"YYYY-MM-DD","meals":[{"slot":"lunch|dinner","items":["..."]}]}]}
```
3. **Normalize:** trim, dedupe, title-case; map to canonical dishes with `rapidfuzz` `token_set_ratio` ≥ 88; unmatched → `dish_id=null`.
4. **Review:** rep sees confidence flags; can search/create dishes; can add/remove rows.
5. **Publish:** validate at least one item per dinner slot in range; set `status='published'`, `published_at=now()`; invalidate Tonight cache.
6. **Fallback:** if Gemini fails, RapidOCR extracts raw lines; if that fails (or exceeds the 512 MB Render limit), the rep types the table manually. The demo seed means OCR is never on the critical path.

### 9.4 Nudge job

- Trigger: GitHub Actions `cron: '0 12 * * *'` (17:30 IST, 90 minutes before the CMR demo service at 19:00) + manual `workflow_dispatch`. `DINNER_SERVICE_TIME` configures the service time; update the workflow cron when it changes.
- Lock: `pg_try_advisory_lock(hashtext('nudge:' || date || ':' || slot))`; release in `finally`.
- Idempotency: unique `(user_id, service_date, meal_slot)`; insert with `ON CONFLICT DO NOTHING`.
- Pilot holdout: `users.pilot_cohort = 'holdout'` (15%) gets no nudge; log `nudge_holdout` so the pilot can compare orders against the treated cohort.
- Batch: 500 users per page; recommendations cached per hostel/budget bucket.
- Channels: push first; email if no active subscription; always in-app.
- Logging: `job_runs.stats = {eligible, matched, nudged, push_sent, email_sent, errors}`.
- Failure: per-user try/except; one bad user never aborts the batch; errors summarized and sent to Sentry (optional).
- Demo: `POST /internal/jobs/nudge?date=2026-12-18&slot=dinner` with the secret, or the `/dev` button (which calls the same service in-process).

### 9.5 Security & privacy

- **Auth:** verify Supabase JWT via JWKS (cache 1 h); audience `authenticated`; reject missing/expired.
- **Roles:** `student` default; `rep` scoped to their hostel; `admin` email allowlist.
- **DB:** RLS enabled on every table; no anon policies; FastAPI uses the service role; browser never sees the service key.
- **Secrets:** `.env` only; Render/Vercel/GitHub secrets; never log tokens or OTPs.
- **Swiggy tokens:** Fernet-encrypted at rest; never returned to the client; refresh rotation persisted.
- **Rate limits:** 60 req/min/user; 5 uploads/min/rep; 3 order confirms/min; 10 auth bootstraps/min.
- **PII:** email + hostel only; no phone stored (Swiggy holds it); `DELETE /v1/me` cascades; 30-day pilot retention.
- **Taste privacy:** dislikes are never shown to restaurants; only aggregated insights; explain "why this nudge?"; opt-out is one tap.
- **Audit:** rep publish and admin access logged in `events`.
- **CORS:** exact origins (`localhost:5173`, Vercel domain); credentials not needed (bearer tokens).
- **Headers:** CSP, `X-Content-Type-Options`, `Referrer-Policy`, HSTS on Vercel.

### 9.6 Observability

- Structured JSON logs: `request_id`, `user_id_hash`, `route`, `status`, `latency_ms`.
- `mcp_calls`: every MCP tool call, latency, status, error code — powers the admin trace.
- `job_runs`: every nudge run with stats.
- `events`: product funnel; admin aggregates with SQL.
- `/health` returns build SHA + provider mode; `/ready` checks DB.
- Sentry optional (free tier) for exceptions; do not block the build on it.

---

## 10. The 5-day build plan (backend first)

> **Reality check:** today is **17 Dec**; submission is **22 Dec**. That is five working days. The abstract now says "5-day sprint" to match. The plan below is deliberately ruthless: backend contract and intelligence first, frontend journey third, integration and demo last.

### 10.1 Day-by-day

| Day | Date | Builder A — backend/data | Builder B — frontend/design | Gate (end of day) |
|---|---|---|---|---|
| **0** | **Thu 17 Dec** (evening) | Supabase project; repo scaffold; FastAPI `/health`; DB schema draft; MCP access application; localhost DCR/PKCE spike | Vite scaffold; tokens/fonts; AppShell + BottomNav; Welcome/Auth static; Vercel project | Repo runs locally; MCP `get_addresses` works on localhost **or** mock is green; design tokens approved |
| **1** | **Fri 18 Dec** | Alembic migration; JWT auth; `/me`, hostels, dishes, dislikes; menu upload + Storage + OCR + review/publish; seed script (hostel, dishes, week, 50 users) | Auth + onboarding wired to API; hostel picker; dislike grid; budget/diet; notification primer; API client + generated types | A new user can log in, onboard, and see the seeded week; rep can publish a draft |
| **2** | **Sat 19 Dec** | Matching engine; `/tonight`; provider interface + mock catalog; Swiggy MCP adapter (addresses, search, menu, cart); ranking; nudge job + push + email; `/internal/jobs/nudge` | Tonight screen: verdict, trigger chips, 3 meal cards, meal sheet, confirm sheet (mock), feedback; notifications inbox; skeletons/empty/error | Seeded user gets a real match and 3 ranked meals; mock order confirm works end-to-end |
| **3** | **Sun 20 Dec** | Swiggy OAuth link + encrypted tokens + refresh; real cart + COD placement + idempotency; order status; admin funnel + MCP trace; rep endpoints polish | Menu week; profile + dislikes editor; activity/orders; rep upload/review/publish UI; admin funnel; PWA manifest + service worker + push permission | One real Swiggy account linked; cart built via MCP; rep publishes from a photo; PWA installable |
| **4** | **Mon 21 Dec** | Fix integration bugs; seed reset; performance; deploy; warm ping; backup mock mode; security pass | Motion polish; accessibility; responsive checks; Lighthouse; demo script; record video; backup recording | Demo video recorded; app live; all must-have flows green; feature freeze at 18:00 |
| **5** | **Tue 22 Dec** | Final smoke test; submission links | Final smoke test; submission links | **Submit by the deadline; no new features** |

### 10.2 Work split

| Area | Owner | Backup |
|---|---|---|
| FastAPI, DB, migrations, auth | A | B |
| OCR, canonicalization, matching, ranking | A | B |
| Swiggy OAuth + MCP adapter + orders | A | B |
| Nudge job, push, email | A | B |
| Design system, screens, motion | B | A |
| PWA, service worker, install | B | A |
| API client + generated types | B | A |
| Seed data, demo reset | Both | — |
| E2E, demo video, submission | Both | — |

**Rules:** A owns `backend/**`; B owns `frontend/**`; both may read anything. Contract changes are announced in the PR description and regenerated the same day. No one merges their own PR without a green CI and a 2-minute review from the other.

### 10.3 Phase gates (definition of done)

**Gate 0 — Foundations**
- `uv run uvicorn app.main:app` and `pnpm dev` both start from a clean clone.
- `/health` returns `{status:"ok", provider:"mock"}`.
- Supabase project reachable; Storage bucket `menus` exists.
- `AGENTS.md`, `.env.example`, README setup steps exist.
- MCP access application submitted; localhost spike documented.

**Gate 1 — Backend core**
- Migration runs on a fresh DB.
- Auth rejects missing/expired JWTs; bootstrap creates a user.
- Dislikes round-trip; menu upload creates a draft; publish sets `published_at`.
- Seed script is idempotent (`--reset` flag).
- `pytest` green; at least 10 tests.

**Gate 2 — Intelligence**
- Matching table tests cover dislike, repeat, no-match, duplicate.
- Ranking tests cover cheapest/fastest/best-value, budget, ETA, dedupe, fewer-than-3.
- Nudge job twice → one nudge per user; no-match user → zero.
- Mock provider returns 3 meals in <100 ms.
- Real MCP smoke test passes on localhost (or is explicitly blocked with a note).

**Gate 3 — Journey**
- Real OAuth link stores encrypted tokens; refresh path tested with a short-lived token.
- Cart totals match `get_food_cart`; confirm places COD; repeat confirm returns the same order.
- Rep upload → review → publish → Tonight updates.
- Frontend: all must-have screens implemented; no placeholder text; no console errors.

**Gate 4 — Demo**
- E2E happy path passes against the seeded backend.
- Lighthouse mobile ≥ 90 performance, PWA installable.
- Video recorded in one take (or two cuts), captioned, < 5 min.
- Backup video with `FOOD_PROVIDER=mock` recorded.
- Submission form fields ready: team name, leader email, PDF, video link.

### 10.4 Branch, PR, CI

- `main` is protected: PR required, CI green, one approval.
- Branches: `feat/be-*`, `feat/fe-*`, `fix/*`, `chore/*`.
- Conventional commits: `feat(api): add tonight endpoint`, `fix(web): sheet drag`.
- PR template: what / why / screenshots or curl / test evidence / contract change?
- CI (`ci.yml`):
  - backend: `uv sync --frozen`, `ruff check`, `ruff format --check`, `pytest -q`;
  - frontend: `pnpm install --frozen-lockfile`, `pnpm lint`, `pnpm tsc`, `pnpm test`, `pnpm build`;
  - contract: regenerate types and fail on diff.
- Deploy: Render auto-deploy on `main`; Vercel auto-deploy on `main`; PR previews on Vercel (free).
- Cron (`nudge.yml`): `30 12 * * *` UTC + `workflow_dispatch`; calls the Render endpoint with the secret; fails loudly.
- Warm (`warm.yml`): every 10 minutes from 08:00–23:00 IST during 17–22 Dec; hits `/internal/jobs/warm`.

### 10.5 OpenCode + VS Code workflow (2 builders)

**`AGENTS.md` at the repo root** (the single source of truth for the coding agent):

```markdown
# Mess Mode — agent rules
Stack: FastAPI + SQLAlchemy async + Supabase; Vite + React 19 + TS + Tailwind v4.
Commands:
- backend: cd backend && uv run pytest -q && uv run ruff check .
- frontend: cd frontend && pnpm lint && pnpm tsc && pnpm test
- contract: cd frontend && pnpm gen:api
Rules:
- Never edit src/api/types.gen.ts by hand.
- Every endpoint change updates OpenAPI + frontend types in the same PR.
- Business rules live in services/, not routes.
- No secrets in code; use .env.example.
- Mobile-first; 44px targets; reduced-motion respected.
- Add a test for every matching/ranking/order-idempotency change.
```

**Session pattern (both builders):**
1. Start one OpenCode session per feature, not per file.
2. Paste the acceptance criteria from this plan + the relevant screen/endpoint.
3. Ask for a short plan first; approve; then implement.
4. Run the verification commands; paste failures back.
5. Review the diff before commit; never accept generated code you cannot explain in the demo.

**Custom commands (optional, `.opencode/command/`):**
- `/be <feature>` — plan + implement backend slice + tests.
- `/fe <screen>` — plan + implement screen against generated types + states.
- `/verify` — run backend + frontend checks and summarize failures.
- `/seed` — reset and reseed the demo data.

**VS Code extensions:** Python, Ruff, ESLint, Prettier, Tailwind CSS IntelliSense, Error Lens, GitLens, Playwright, Supabase. **Launch configs:** FastAPI (uvicorn) and Chrome against `localhost:5173`. **Tasks:** `dev:api`, `dev:web`, `test:all`, `seed`.

**Two-person etiquette:** daily 15-minute sync (yesterday / today / blockers); one shared GitHub Project board; no force-push to `main`; feature freeze Day 4 at 18:00.

---

## 11. Test & demo plan

### 11.1 Test pyramid

| Level | What | Tool | Target |
|---|---|---|---|
| Unit | Matching rules, ranking, canonicalization, OCR parser, idempotency decision | pytest | 100% branches on matching/ranking |
| API | Bootstrap, dislikes, tonight, feedback, rep publish, order confirm | pytest + httpx AsyncClient + SQLite override | 8 happy paths + 6 error paths |
| Component | VerdictCard, MealCard, DislikeGrid, OrderConfirmSheet | Vitest + Testing Library | Key states |
| E2E | Onboarding → Tonight → meal → confirm → feedback (mock provider) | Playwright | 1 green test on CI |
| Manual | Real Swiggy link + cart + COD (staging) | Checklist | 1 successful run before recording |

**Test data:** `backend/scripts/seed.py --reset` creates the deterministic week and users. Tests use a separate `TEST_DATABASE_URL` (SQLite for speed; avoid Postgres-only types in core logic).

### 11.2 Demo script (3–4 minutes)

| Time | Shot | Narration |
|---|---|---|
| 0:00–0:20 | Title card + campus B-roll (or a still) | "Hostel students don't hate mess food. They hate four specific dishes — and they decide too late." |
| 0:20–0:50 | Phone: onboarding dislikes | "Six taps. Bitter gourd, ridge gourd, gourd & pumpkin, mixed veg, dal, egg curry. Budget ₹120." |
| 0:50–1:20 | Phone: 5:30 PM nudge arrives | "Ninety minutes before dinner, Mess Mode checks tonight's menu. Bitter gourd is on it. One nudge — not a daily spam." |
| 1:20–2:00 | Tonight + meal sheet | "Three options fit ₹120 all-in. Meal prices ₹99/₹109/₹101; estimated totals ₹109/₹119/₹111. Every ETA is checked against 7:30 close." |
| 2:00–2:40 | Confirm sheet + place order | "Address, cart, COD, total. One confirm places it through Swiggy MCP. Here's the live tool trace." |
| 2:40–3:10 | Rep flow | "The rep photographs the weekly menu. OCR drafts it; two corrections; publish. Tomorrow's matches update." |
| 3:10–3:40 | Admin funnel | "Nudges sent, opened, meals viewed, orders, feedback. This is the 30-day pilot scorecard." |
| 3:40–4:00 | Closing card | "Skip the mess, not the meal." |

**Recording rules:** phone mirroring at 390×844; large tap targets; no notifications from other apps; airplane-mode backup; record the mock-provider version first, then the real MCP version; keep both.

### 11.3 Failure drills (rehearse before recording)

1. **MCP token expired** → re-link screen appears; mock still serves meals.
2. **Restaurant closed between search and cart** → re-rank; no dead end.
3. **Place order 5xx** → "Checking your order…" then `get_food_orders`; no double order.
4. **No menu published** → "Menu not up yet" + in-app note; no crash.
5. **Push denied** → in-app inbox still shows the nudge; email fallback.
6. **Offline** → last Tonight payload + banner; no blank screen.
7. **Render cold start** → warm ping before demo; loading skeleton under 2 s.

### 11.4 Submission checklist

- [ ] 5-slide business case PDF (≤ 5 slides) exported.
- [ ] Prototype video ≤ 5 min, accessible link (unlisted YouTube / Drive).
- [ ] Repo README with setup + demo credentials (if any).
- [ ] Live demo URL (Vercel) + API health URL.
- [ ] Tally form: same team name + leader email as registration.
- [ ] No public showcase of the prototype before Swiggy approval (per the rules).
- [ ] Backup: video file, mock mode, local seeded DB, screenshots.

---

## 12. Risks & mitigations

| # | Risk | Likelihood | Impact | Mitigation | Owner | Trigger |
|---|---|---|---|---|---|---|
| 1 | MCP production access not approved by 22 Dec | Medium | High | Localhost/staging works self-serve; mock provider identical; record real calls on localhost; apply Day 0 with video | A | No staging credentials by Day 2 |
| 2 | OAuth redirect URI rejected | Medium | High | Use localhost callback for the demo; email builders@swiggy.in; fallback mock for deployed | A | DCR/authorize 400 |
| 3 | OCR misreads the menu | High | Medium | Gemini structured output + RapidOCR fallback + mandatory rep review; seed the demo week | A | Confidence < 0.7 on > 20% lines |
| 4 | Render cold start / 512 MB | Medium | Medium | Warm ping every 10 min; no local OCR in prod; cache; keep demo session warm | A | p95 > 2 s after warm |
| 5 | Web Push fails on iOS | High | Low | Demo on Android/Chrome; in-app inbox + email fallback | B | Permission unsupported |
| 6 | 5-day scope creep | High | High | Must/stretch/cut table; feature freeze Day 4 18:00 | Both | Any stretch item started before Gate 3 |
| 7 | Double order on retry | Low | High | `order_intents` + `get_food_orders` check + COD + confirm sheet | A | 5xx on place |
| 8 | Supabase email rate limit | Medium | Medium | Resend SMTP; dev demo shortcut; resend timer | A | OTP 429 |
| 9 | Two builders conflict | Medium | Medium | File ownership, contract-first, PR review, daily sync | Both | Merge conflict > 30 min |
| 10 | Demo data drifts | Medium | Medium | Idempotent seed + `/dev` reset + recorded backup | Both | Tonight shows wrong dishes |
| 11 | Taste-privacy objection | Low | Medium | Opt-in, delete, no restaurant sharing, explainable nudge | B | Judge question |
| 12 | ₹1000 cart cap | Low | Low | Budget ≤ ₹120; assert in prepare | A | Cart > 1000 |

---

## 13. Cost sheet

| Service | Free tier used | Our usage | Cost |
|---|---|---|---|
| Supabase | 500 MB DB, 1 GB storage, 50k MAU auth | < 50 MB DB, < 200 MB photos, 50 users | ₹0 |
| Render | 750 h/month, 512 MB | 1 web service, warm during demo | ₹0 |
| Vercel | Hobby static + previews | 1 project | ₹0 |
| GitHub | Actions 2,000 min/month (private) | CI + cron + warm ping | ₹0 |
| Gemini API | Free tier (Flash) | < 100 OCR calls | ₹0 |
| Resend | 100 emails/day | < 50 nudges/day | ₹0 |
| Web Push | VAPID, browser-native | Unlimited | ₹0 |
| Domain | `*.vercel.app` / `*.onrender.com` | Free subdomains | ₹0 |
| **Total** | | | **₹0** |

> Free tiers change; verify limits at signup. No paid SMS, no paid maps, no paid LLM required for the demo.

---

## 14. Appendices

### A. Environment variables

**Backend (`backend/.env`)**
```
APP_ENV=local
API_BASE_URL=http://localhost:8000
WEB_BASE_URL=http://localhost:5173
DATABASE_URL=postgresql+asyncpg://...
SUPABASE_URL=https://<project>.supabase.co
SUPABASE_ANON_KEY=...
SUPABASE_SERVICE_ROLE_KEY=...
SUPABASE_JWT_AUD=authenticated
SUPABASE_JWKS_URL=https://<project>.supabase.co/auth/v1/.well-known/jwks.json
AUTH_MODE=dual                 # dev | supabase | clerk | dual
CLERK_ISSUER_URL=https://<instance>.clerk.accounts.dev
CLERK_JWKS_URL=                # optional; defaults to issuer/.well-known/jwks.json
CLERK_SECRET_KEY=              # server-only; never expose to Vite
SUPABASE_STORAGE_BUCKET=menus
FOOD_PROVIDER=auto            # auto | mock | swiggy
SWIGGY_MCP_URL=https://mcp.swiggy.com/food
SWIGGY_OAUTH_BASE=https://mcp.swiggy.com
SWIGGY_CLIENT_ID=             # from DCR, cached
SWIGGY_REDIRECT_URI=http://localhost:8000/v1/integrations/swiggy/callback
TOKEN_ENCRYPTION_KEY=         # Fernet
GEMINI_API_KEY=               # optional if RapidOCR only
RESEND_API_KEY=               # optional email fallback
EMAIL_FROM=Mess Mode <hello@...>
VAPID_PUBLIC_KEY=...
VAPID_PRIVATE_KEY=...
VAPID_SUBJECT=mailto:...
INTERNAL_CRON_SECRET=...
SENTRY_DSN=                   # optional
```

**Frontend (`frontend/.env`)**
```
VITE_API_BASE_URL=http://localhost:8000
VITE_CLERK_PUBLISHABLE_KEY=pk_...
VITE_VAPID_PUBLIC_KEY=...
VITE_DEMO_MODE=1
```

Never commit real values. `.env.example` documents every key.

### B. Canonical dish seed list (with aliases)

| Canonical | Aliases (examples) | Default trigger? |
|---|---|---|
| Bitter gourd fry | karela, kakarakaya, beerakaya fry | Yes |
| Ridge gourd curry | beerakaya, turai, dodka | Yes |
| Gourd & pumpkin curry | sorakaya, kaddu, lauki, anapakaya | Yes |
| Mixed veg curry | mixed veg, vegetable curry | Yes |
| Plain dal | dal, pappu, sambar dal | Yes |
| Sambar | sambar, sambhar | No |
| Egg curry | egg curry, kodi guddu | Yes |
| Veg pulao | pulao, veg rice | No |
| Lemon rice | chitranna, nimmakaya rice | No |
| Curd rice | daddojanam, perugu annam | No |
| Chapati | roti, phulka | No |
| Paneer butter masala | paneer, PBM | No |
| Chicken curry | chicken, kodi kura | No |
| Fried rice | veg fried rice, FR | No |
| Manchurian | veg manchurian, gobi manchurian | No |
| Paneer kathi roll | kathi roll, wrap | No |
| Mini thali | thali, meals | No |
| Veg biryani | biryani, veg dum biryani | No |
| Idli | idly | No |
| Dosa | dosa, masala dosa | No |
| Upma | uppuma | No |
| Poha | poha, avalakki | No |
| Aloo paratha | paratha, aloo parantha | No |
| Rajma | rajma curry | No |
| Chole | chana masala, chole | No |

The list is editable in the rep review screen; new dishes are created on the fly.

### C. Copy deck

- **Tagline:** "We know what's for dinner before you decide to skip it."
- **Nudge title:** "Tonight's mess has a dish you usually skip."
- **Nudge body:** "3 meal totals of ₹120 or less can reach you before 7:30. Review the cart before ordering."
- **Verdict (match):** "Skip tonight? Likely yes."
- **Verdict (no match):** "Mess is safe tonight."
- **Trigger chip:** "Bitter gourd is on the menu" / "2nd time this week"
- **Meal ranks:** "Cheapest" / "Fastest" / "Best value"
- **Confirm:** "Review order" → "Place order · ₹99 · Cash on delivery"
- **Success:** "Order placed. Arriving by 7:05."
- **Feedback:** "Did you skip?" → "Skipped mess" / "Ate mess" / "Ordered"
- **Empty menu:** "The menu isn't up yet. We'll check again at 5 PM."
- **No recommendations:** "No verified cart totals under ₹120 can make it before 7:30. Try raising your budget."
- **Privacy:** "Your dislikes are yours. We never show them to restaurants, and you can delete them anytime."
- **Closing:** "Skip the mess, not the meal."

### D. Five-slide mapping (business case → prototype)

| Slide | Claim | Demo moment | Metric on screen |
|---|---|---|---|
| 1. Campus insight | 72% dislike 4+ meals; 66% decide < 30 min | Onboarding + nudge timing | 72%, 66% |
| 2. Solution | Snap → match → 90-minute pre-dinner nudge → 3 meals → review cart | Tonight + meal sheet | 3 options, estimated totals ₹109/₹119/₹111 |
| 3. User journey | Student + rep + Swiggy in one loop | Rep publish + student order | OCR → publish → nudge |
| 4. Business impact | GOV, frequency, data asset | Admin funnel | Nudges → orders → feedback |
| 5. Execution | 5-day build, 30-day pilot, risks | MCP trace + live app | 5 days, ₹0 stack |

### E. Open questions (answer before `Begin Develop`)

1. **Swiggy MCP access:** do you already have a Builders Club account/credentials, or should the plan assume the Day 0 application + localhost staging?
2. **Demo identity:** which Swiggy account will be linked for the real order? (Use a personal account; no need to share credentials — the OAuth consent stays in the browser.)
3. **Brand fonts:** Archivo/Inter/Instrument Serif are free and cross-platform; the abstract uses Bahnschrift (Windows-only). Confirm the app can use the free set.
4. **Demo device:** Android/Chrome is the safest for Web Push; confirm that is available for recording.
5. **Repo hygiene:** the abstract PDF and `docs/` are currently uncommitted. Commit them before the build so the history is clean.

### F. Student identity and college directory

- Configure Clerk for Google OAuth and disable other sign-in strategies if Google-only access is required.
- Student accounts require a verified primary Google email ending in `.ac.in` or `.edu.in`. Rep/admin allowlisted accounts may use their configured address.
- An academic email suffix proves control of an academic-domain mailbox, not current enrollment or affiliation with the selected college.
- `AuthIdentity` maps Clerk subjects (and legacy Supabase subjects) to the existing `users.id`. A verified email match links old records without replacing internal user IDs. Profile and order history remain in Mess Mode's database, not Gmail.
- The bundled snapshot contains 5,930 unique AICTE engineering/technology institutions for academic year 2026–27, retrieved from the [AICTE approved-institutions dashboard](https://facilities.aicte-india.org/dashboard/pages/angulardashboard.php) on 2026-12-18. AICTE says dashboard information is based on institution self-disclosure. The catalog is not proof of enrollment and may omit institutions exempt from AICTE approval; it is not a complete list of every Indian higher-education institution.

---

## 15. What happens on `Begin Develop`

1. Create the `backend/` and `frontend/` scaffolds, `AGENTS.md`, `.env.example`, CI, and the seed script.
2. Stand up Supabase (DB, auth, storage) and deploy the health endpoint to Render.
3. Build the backend in the Gate 1 → Gate 2 order, with the mock provider green before the real MCP adapter.
4. Build the frontend against generated types, screen by screen, with the states table above.
5. Integrate, seed, rehearse, record, submit.

**No feature outside the must-ship list starts before Gate 3 is green.**
