# ZUBELIN PARIS — Luxury Perfume E-Commerce

## Original Problem Statement
> Create a full perfume brand website — premium quality with luxury look and feel, best UX.

## Brand
- Name: **ZUBELIN PARIS**
- Tagline: "Inspired by journeys. Crafted for memories."
- Logo: gold-on-cream ZP monogram with Eiffel Tower (presented as cream "atelier seal" tile on dark surfaces)

## Architecture
- **Backend** (FastAPI + Motor/MongoDB): split into `server.py` (core + Stripe), `auth.py` (auth router), `account.py` (orders/addresses/wishlist)
- **Frontend** (React + Tailwind + shadcn + framer-motion + Lenis): SPA with React Router, AuthContext, CartContext
- **Payments**: emergentintegrations Stripe Checkout. Server is source of truth for prices.
- **Auth**: JWT email/password (bcrypt, httpOnly cookies, 1-day access + 30-day refresh) + Emergent-managed Google OAuth (same `users` collection, linked by email). Brute-force lockout uses both `{forwarded_ip}:{email}` and `email-only` identifiers to defend against rotating ingress pods.
- **Email**: Resend (currently in dev fallback — RESEND_API_KEY=re_REPLACE_ME). Forgot-password returns `dev_reset_url` in JSON until a real key is set.
- **State**: cart in `localStorage` via `useReducer` lazy init (no race on navigation)

## Routes
- `/` Home (hero + manifesto + logo seal + featured grid + brand story + notes)
- `/collection` (filters + sort)
- `/product/:slug` (notes pyramid + add to cart + wishlist heart)
- `/cart` (full cart + checkout)
- `/checkout/success` (Stripe status polling, clears cart on `paid`)
- `/about`
- `/contact` (persisted to `contact_messages`)
- `/login` `/signup` `/forgot-password` `/reset-password?token=...`
- `/auth/callback` (Google OAuth return — also runs when `#session_id=` in URL fragment via App router synchronous check)
- `/account` (protected: Profile · Orders · Addresses · Wishlist · Security tabs)

## Auth Endpoints (under /api/auth)
register, login, logout, refresh, me, change-password, forgot-password, reset-password, google-session

## Account Endpoints (under /api/account)
orders, addresses (CRUD), wishlist (add/list/delete)

## Implemented
- **2026-06-23**:
  - MVP: 7 brand pages + cart + Stripe checkout + contact form
  - Rebrand: Maison Noiré → ZUBELIN PARIS (full text + logo seal treatment)
  - Auth: signup / login / forgot-password / reset-password / Google OAuth / account dashboard with 5 tabs / wishlist heart on cards / protected /account / brute-force lockout (IP+email and email-only keys)
- **Testing**: iteration_2 — 16/17 backend pytest passing; the one brute-force failure was due to K8s ingress IP rewriting, fixed by honoring X-Forwarded-For + dual-key lockout. Frontend 100% on tested flows.

## Backlog
- P0: Set `RESEND_API_KEY` to a real key to enable password-reset emails (currently dev fallback returns `dev_reset_url`)
- P1: Sample / Discovery Set ($60) — top conversion lever for niche fragrance houses
- P1: Address auto-fill at checkout for logged-in users
- P1: Order detail page (currently just a list)
- P1: Newsletter signup persisted to MongoDB
- P2: Multi-currency switcher
- P2: i18n (EN / FR)
- P2: Order confirmation email (Resend)
- P2: 2FA

## Next Action Items
- User to provide a real Resend API key OR confirm "skip Resend for now" so forgot-password keeps using dev fallback indefinitely
- User to provide a transparent-background logo PNG if they want the logo inline in header next to the wordmark (current cream-seal treatment is intentional)
