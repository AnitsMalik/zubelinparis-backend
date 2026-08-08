# Security & Architecture Documentation — ZUBELIN

This document details the security design, OWASP Top 10 mitigation strategies, authentication mechanics, HTTP header enforcement, and performance practices implemented in **ZUBELIN Artificial Jewellery E-Commerce**.

---

## 1. Security by Design & OWASP Top 10 Compliance

| OWASP Vulnerability | Mitigation Implementation |
| :--- | :--- |
| **A01: Broken Access Control** | Role-Based Access Control (RBAC) enforced via `@require_admin` FastAPI dependencies and JWT token validation. |
| **A02: Cryptographic Failures** | Passwords hashed using bcrypt/argon2 algorithm (`passlib.context`). Secrets stored in `.env` and never exposed in client code. |
| **A03: Injection (SQLi/XSS)** | SQLAlchemy Async ORM used for parameterized queries to prevent SQL injection. React JSX escapes dynamic content by default. |
| **A04: Insecure Design** | Rate limiting, brute-force tracking (`LoginAttempt`), honeypot spam protection on contact forms (`hp` field). |
| **A05: Security Misconfiguration** | Custom middleware sets OWASP-recommended HTTP response headers (`X-Frame-Options`, `CSP`, `HSTS`, `nosniff`). |
| **A07: Identification & Auth** | Dual token strategy (Access + Refresh token) with `HttpOnly`, `SameSite=Lax`, `Secure` cookies. |
| **A09: Security Logging** | Centralized Python `logging` module captures security events without logging credentials or raw JWTs. |

---

## 2. Authentication & Authorization Architecture

- **JWT Storage**: Returned in `HttpOnly` cookies (`access_token`, `refresh_token`), preventing XSS access to tokens.
- **Role-Based Access Control (RBAC)**:
  - `admin`: Full CRUD access over products, customers, analytics, orders, and system settings.
  - `customer`: Account management, cart, checkout, address book, wishlist.
- **Brute-Force Lockout**: 5 failed login attempts trigger a 15-minute temporary lockout (`429 Too Many Requests`).

---

## 3. HTTP Security Headers Middleware

Enforced automatically via FastAPI middleware in `backend/server.py`:

```http
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

---

## 4. Form & Input Validation

- **Pydantic Validation**: All API inputs strictly validated via Pydantic models with min/max character limits.
- **Honeypot Spam Protection**: Contact form includes an invisible `hp` honeypot input field. Automated bot submissions filling this field are silently ignored.
- **No Unsafe HTML Injection**: Dynamic inputs render safely using React data bindings.

---

## 5. Performance & Deployment Optimization

- **Vite & React Code Splitting**: Route-based dynamic imports for lightweight initial bundle sizes.
- **Docker Production Image**: Multi-stage build (`Dockerfile`) minimizing production container footprints.
- **GitHub Actions CI**: Automated test & build validation pipeline (`.github/workflows/ci.yml`).
