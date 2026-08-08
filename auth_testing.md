# ZUBELIN PARIS — Auth Testing Playbook (for testing agent)

## Backend
- Stack: FastAPI on `/api` prefix, MongoDB (Motor), cookies are httpOnly samesite=lax secure=true.
- Auth module: `/app/backend/auth.py` (build_auth_router)
- Account module: `/app/backend/account.py` (build_account_router)
- Server: `/app/backend/server.py`
- All cookies require `withCredentials: true` (axios) / `credentials: 'include'` (fetch).
- The CORS allow_origins list contains only `FRONTEND_URL` and `http://localhost:3000` — never wildcard.

## Critical Endpoints
- POST `/api/auth/register` body `{name, email, password}` → 200 user + sets `access_token`/`refresh_token` cookies
- POST `/api/auth/login` body `{email, password}` → 200 user + cookies. After 5 failures from same `{ip}:{email}` returns 429 for 15 minutes.
- POST `/api/auth/logout` → 200, clears cookies
- GET  `/api/auth/me` → 200 user when cookie present; 401 otherwise
- POST `/api/auth/refresh` → 200 user + rotates JWT cookies
- POST `/api/auth/forgot-password` body `{email}` → 200 (no enumeration). When `RESEND_API_KEY=re_REPLACE_ME` (dev), the response includes `dev_reset_url`.
- POST `/api/auth/reset-password` body `{token, password}` → 200, password updated
- POST `/api/auth/change-password` body `{current_password, new_password}` (auth required) → 200
- POST `/api/auth/google-session` — header `X-Session-ID` exchanges Emergent OAuth session_id. Not testable in headless without a real Google sign-in; verify the endpoint exists and returns 400/401 for invalid IDs.

## Account
- GET `/api/account/orders` → list of payment_transactions where `user_id` matches
- CRUD `/api/account/addresses` and `/api/account/wishlist` (latter uses upsert).

## Pre-seeded admin
- email: `admin@zubelinparis.com`
- password: `Zubelin#2026`

## Test plan
1. Register a NEW unique user → expect 200 + me works.
2. Logout → /me returns 401.
3. Login with the admin → /me returns role=admin.
4. Forgot password for admin → response has `ok:true` + `dev_reset_url`.
5. Extract token from URL, POST /api/auth/reset-password with a new password → success.
6. Login again with the NEW password → success.
7. Reset back to "Zubelin#2026" to keep credentials valid.
8. Account: POST address, GET addresses, DELETE address.
9. Wishlist: POST {slug:"noir-absolu"}, GET wishlist, DELETE → empty.
10. Checkout while logged in → resulting transaction has `user_id` set, account/orders returns it.
11. Brute force: 6 rapid logins with wrong password → expect 429 on the 6th.
