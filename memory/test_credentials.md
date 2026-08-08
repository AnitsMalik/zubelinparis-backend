# ZUBELIN PARIS — Test Credentials

## Admin
- Email: `admin@zubelinparis.com`
- Password: `Zubelin#2026`
- Role: `admin`

## Test Customer (created via /api/auth/register during dev)
- Email: `test1@example.com`
- Password: `Test#12345`
- Role: `customer`

You can register additional test users at `/signup`.

## Auth Endpoints
- POST `/api/auth/register` — body `{name, email, password}` → sets `access_token` + `refresh_token` cookies
- POST `/api/auth/login` — body `{email, password}` → sets cookies
- POST `/api/auth/logout` — clears cookies + Google session row
- POST `/api/auth/refresh` — rotates JWT via refresh_token cookie
- GET  `/api/auth/me` — current user
- PUT  `/api/auth/me` — body `{name?}`
- POST `/api/auth/change-password` — body `{current_password, new_password}`
- POST `/api/auth/forgot-password` — body `{email}`. When Resend isn't configured, returns `dev_reset_url` in the response and logs it to backend.
- POST `/api/auth/reset-password` — body `{token, password}`
- POST `/api/auth/google-session` — header `X-Session-ID` (Emergent OAuth callback)

## Account Endpoints (require auth cookie)
- GET    `/api/account/orders`
- GET    `/api/account/addresses`
- POST   `/api/account/addresses`
- PUT    `/api/account/addresses/{id}`
- DELETE `/api/account/addresses/{id}`
- GET    `/api/account/wishlist`
- POST   `/api/account/wishlist`       — body `{slug}`
- DELETE `/api/account/wishlist/{slug}`

## Notes
- Cookies are httpOnly, samesite=lax, secure=true (preview/prod is HTTPS).
- Frontend axios calls must include `withCredentials: true`.
- Brute-force lockout: 5 failed login attempts per `{ip}:{email}` triggers a 15-minute 429.
- Google sign-in uses Emergent-managed OAuth (`auth.emergentagent.com`) and shares the same `users` collection (linked by email).
- Resend is currently in dev fallback (`RESEND_API_KEY=re_REPLACE_ME`). When the user provides a real key the forgot-password flow will email instead of returning the URL.
