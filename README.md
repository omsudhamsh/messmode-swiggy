# Mess Mode

Prototype for Swiggy Food for Thought 2.0.

Mess Mode helps hostel students who are deciding whether to skip the mess. It reads the week's mess menu, learns which dishes the student dislikes, and shortly before service suggests three affordable Swiggy alternatives with a one-tap cart.

## Problem

Hostel students decide every day whether to eat at the mess or order outside. The menu lives in one place (a notice board, WhatsApp or a menu app) and the order happens in another (Swiggy). Nothing connects the two moments.

## Solution

1. **Menu ingestion:** a student photographs the weekly mess menu. OCR turns it into a structured menu shared with the hostel. The student can correct it.
2. **Taste setup:** the student swipes through common mess dishes once to mark dislikes.
3. **Mess regret score:** each upcoming mess meal is scored against the student's dislikes. If the score is low, no nudge is sent.
4. **Nudge:** if the score is high, the student gets an alert before service with three alternatives under the student's budget.
5. **One-tap cart:** the chosen alternative is added to a Swiggy cart through Swiggy MCP.
6. **Feedback:** a post-meal "was it worth it?" tap updates the taste profile.

## Swiggy MCP tools used

- `get_addresses`
- `search_restaurants` / `search_menu`
- `get_restaurant_menu`
- `update_food_cart`
- `get_food_cart`

The demo stops at the cart. `place_food_order` is not called.

## Modes

- **Live:** calls Swiggy's MCP server with the user's OAuth session.
- **Fixture:** replays real MCP responses recorded earlier, behind the same interface. Used when live OAuth access isn't available. The demo video labels this as simulated.

## Tech stack

- Frontend: React (Vite) PWA with web push
- Backend: FastAPI (Python)
- Database: MongoDB Atlas (free tier)
- OCR: EasyOCR or Tesseract, with a manual-correction screen
- Dish matching: `rapidfuzz` against a hand-built dish taxonomy
- Taste model: Beta-Bernoulli per dish category
- MCP client: Python `mcp` SDK

## Scope

**In scope:** menu photo to structured menu, taste setup, regret score, nudge, alternatives via MCP, cart, feedback tap.

**Out of scope:** payments, real order placement, delivery tracking, a rider-side app, mess-contractor integration.

## Run locally

Backend:

    cd backend
    pip install -r requirements.txt
    uvicorn app.main:app --reload

Frontend:

    cd frontend
    npm install
    npm run dev

Environment variables (`backend/.env`):

    MONGODB_URI=<your Atlas connection string>
    MCP_MODE=fixture   # or "live"

## Notes

- The repository must stay private. The competition rules restrict public sharing of submissions.
- Taste profiles are stored per user and are not shared with the hostel.
- Hostel menus are shared within the hostel. Student taste data is not.
