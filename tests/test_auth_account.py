"""Comprehensive backend tests for ZUBELIN PARIS auth + account flows.

Run with:
    pytest /app/backend/tests/test_auth_account.py -v --tb=short \
      --junitxml=/app/test_reports/pytest/pytest_results.xml
"""
import os
import re
import uuid
import time
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://premium-fragrance-13.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@zubelin.com")
ADMIN_PASS = os.environ.get("ADMIN_PASSWORD", "Zubelin#2026")


def _unique_email() -> str:
    return f"test_{uuid.uuid4().hex[:10]}@gmail.com"


# ---------------- AUTH ----------------
class TestAuthRegisterLoginMe:
    def setup_method(self):
        self.s = requests.Session()
        self.email = _unique_email()
        self.password = "Test#12345"
        self.name = "Test User"

    def test_01_register_sets_cookies(self):
        r = self.s.post(f"{API}/auth/register",
                        json={"name": self.name, "email": self.email, "password": self.password})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["email"] == self.email
        assert data["name"] == self.name
        assert "user_id" in data
        assert "_id" not in data
        assert "password_hash" not in data
        assert "access_token" in self.s.cookies
        assert "refresh_token" in self.s.cookies

    def test_02_register_duplicate_returns_400(self):
        self.s.post(f"{API}/auth/register",
                    json={"name": self.name, "email": self.email, "password": self.password})
        r2 = self.s.post(f"{API}/auth/register",
                         json={"name": self.name, "email": self.email, "password": self.password})
        assert r2.status_code == 400

    def test_03_me_with_cookies(self):
        self.s.post(f"{API}/auth/register",
                    json={"name": self.name, "email": self.email, "password": self.password})
        r = self.s.get(f"{API}/auth/me")
        assert r.status_code == 200
        data = r.json()
        assert data["email"] == self.email
        assert "_id" not in data
        assert "password_hash" not in data

    def test_04_logout_clears_cookies(self):
        self.s.post(f"{API}/auth/register",
                    json={"name": self.name, "email": self.email, "password": self.password})
        r = self.s.post(f"{API}/auth/logout")
        assert r.status_code == 200
        r2 = self.s.get(f"{API}/auth/me")
        assert r2.status_code == 401


class TestAdminLogin:
    def test_admin_login(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASS})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["email"] == ADMIN_EMAIL
        assert d["role"] == "admin"
        assert "_id" not in d
        # me check
        me = s.get(f"{API}/auth/me")
        assert me.status_code == 200
        assert me.json()["role"] == "admin"

    def test_admin_login_wrong_password(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": "WRONG_PASS"})
        assert r.status_code == 401


class TestRefresh:
    def test_refresh_rotates(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASS})
        assert r.status_code == 200
        access_before = s.cookies.get("access_token")
        time.sleep(1)
        rr = s.post(f"{API}/auth/refresh")
        assert rr.status_code == 200, rr.text
        access_after = s.cookies.get("access_token")
        assert access_after is not None
        assert access_after != access_before


class TestForgotResetPassword:
    """Forgot password → reset → login with new pwd → reset back."""

    def test_forgot_reset_admin_full_cycle(self):
        # Step 1: forgot password
        s = requests.Session()
        r = s.post(f"{API}/auth/forgot-password", json={"email": ADMIN_EMAIL})
        assert r.status_code == 200
        body = r.json()
        assert body.get("ok") is True
        assert "dev_reset_url" in body, f"Expected dev_reset_url (Resend in dev). Body: {body}"
        url = body["dev_reset_url"]
        m = re.search(r"token=([A-Za-z0-9_\-]+)", url)
        assert m, f"No token in URL: {url}"
        token = m.group(1)

        new_password = "Temp#NewPwd2026"
        # Step 2: reset password
        r2 = s.post(f"{API}/auth/reset-password", json={"token": token, "password": new_password})
        assert r2.status_code == 200, r2.text

        # Step 3: token cannot be reused
        r2b = s.post(f"{API}/auth/reset-password", json={"token": token, "password": "Another#Pwd123"})
        assert r2b.status_code == 400

        # Step 4: login with new
        s2 = requests.Session()
        lr = s2.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": new_password})
        assert lr.status_code == 200, lr.text

        # Step 5: change_password — restore back to Zubelin#2026
        cp = s2.post(f"{API}/auth/change-password",
                     json={"current_password": new_password, "new_password": ADMIN_PASS})
        assert cp.status_code == 200, cp.text

        # Step 6: confirm restored password works
        s3 = requests.Session()
        lr2 = s3.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASS})
        assert lr2.status_code == 200, lr2.text


class TestChangePassword:
    def test_change_password_old_no_longer_works(self):
        email = _unique_email()
        password = "Init#Pwd1234"
        s = requests.Session()
        s.post(f"{API}/auth/register", json={"name": "CP User", "email": email, "password": password})

        new = "Newer#Pwd1234"
        r = s.post(f"{API}/auth/change-password",
                   json={"current_password": password, "new_password": new})
        assert r.status_code == 200

        # old fails
        s2 = requests.Session()
        r2 = s2.post(f"{API}/auth/login", json={"email": email, "password": password})
        assert r2.status_code == 401
        # new works
        r3 = s2.post(f"{API}/auth/login", json={"email": email, "password": new})
        assert r3.status_code == 200


class TestBruteForceLockout:
    def test_six_failures_triggers_429(self):
        email = _unique_email()
        s = requests.Session()
        s.post(f"{API}/auth/register",
               json={"name": "BF User", "email": email, "password": "RealPwd#1234"})
        codes = []
        for _ in range(6):
            r = requests.post(f"{API}/auth/login", json={"email": email, "password": "WRONG#PWD1"})
            codes.append(r.status_code)
        # First 5 should be 401, 6th should be 429
        assert codes[:5].count(401) == 5, f"Expected first 5 = 401, got: {codes}"
        assert codes[5] == 429, f"Expected 429 on 6th, got: {codes}"


class TestGoogleSession:
    def test_invalid_session_id_rejected(self):
        r = requests.post(f"{API}/auth/google-session",
                          headers={"X-Session-ID": "not_a_real_session_id_xxx"})
        assert r.status_code in (401, 502), f"Expected 401 or 502, got {r.status_code}: {r.text}"

    def test_missing_session_id_400(self):
        r = requests.post(f"{API}/auth/google-session")
        assert r.status_code == 400


# ---------------- ACCOUNT ----------------
class TestAddresses:
    def setup_method(self):
        self.s = requests.Session()
        email = _unique_email()
        self.s.post(f"{API}/auth/register",
                    json={"name": "Addr User", "email": email, "password": "Init#Pwd1234"})

    def test_addresses_requires_auth(self):
        r = requests.get(f"{API}/account/addresses")
        assert r.status_code == 401

    def test_address_crud(self):
        body = {
            "label": "Home",
            "full_name": "Test User",
            "line1": "1 Rue de Paris",
            "city": "Paris",
            "postal_code": "75001",
            "country": "France",
        }
        r = self.s.post(f"{API}/account/addresses", json=body)
        assert r.status_code == 200, r.text
        addr = r.json()
        assert addr["full_name"] == "Test User"
        addr_id = addr["id"]
        assert "_id" not in addr

        r2 = self.s.get(f"{API}/account/addresses")
        assert r2.status_code == 200
        assert any(a["id"] == addr_id for a in r2.json())

        body["full_name"] = "Updated Name"
        r3 = self.s.put(f"{API}/account/addresses/{addr_id}", json=body)
        assert r3.status_code == 200
        assert r3.json()["full_name"] == "Updated Name"

        r4 = self.s.delete(f"{API}/account/addresses/{addr_id}")
        assert r4.status_code == 200

        # 404 after deletion
        r5 = self.s.delete(f"{API}/account/addresses/{addr_id}")
        assert r5.status_code == 404


class TestWishlist:
    def setup_method(self):
        self.s = requests.Session()
        email = _unique_email()
        self.s.post(f"{API}/auth/register",
                    json={"name": "Wish User", "email": email, "password": "Init#Pwd1234"})

    def test_wishlist_add_idempotent_delete(self):
        r1 = self.s.post(f"{API}/account/wishlist", json={"slug": "kundan-pearl-choker-set"})
        assert r1.status_code == 200
        # duplicate add idempotent
        r1b = self.s.post(f"{API}/account/wishlist", json={"slug": "kundan-pearl-choker-set"})
        assert r1b.status_code == 200

        r2 = self.s.get(f"{API}/account/wishlist")
        assert r2.status_code == 200
        slugs = [it["slug"] for it in r2.json()]
        assert slugs.count("kundan-pearl-choker-set") == 1

        r3 = self.s.delete(f"{API}/account/wishlist/kundan-pearl-choker-set")
        assert r3.status_code == 200
        r4 = self.s.get(f"{API}/account/wishlist")
        assert all(it["slug"] != "kundan-pearl-choker-set" for it in r4.json())

    def test_wishlist_clear_all(self):
        self.s.post(f"{API}/account/wishlist", json={"slug": "kundan-pearl-choker-set"})
        self.s.post(f"{API}/account/wishlist", json={"slug": "solitaire-ad-diamond-pendant-necklace"})
        r1 = self.s.get(f"{API}/account/wishlist")
        assert r1.status_code == 200
        assert len(r1.json()) == 2

        r2 = self.s.delete(f"{API}/account/wishlist")
        assert r2.status_code == 200

        r3 = self.s.get(f"{API}/account/wishlist")
        assert r3.status_code == 200
        assert len(r3.json()) == 0


class TestCheckoutLinkedToUser:
    def test_logged_in_checkout_records_user_id(self):
        s = requests.Session()
        email = _unique_email()
        s.post(f"{API}/auth/register",
               json={"name": "Pay User", "email": email, "password": "Init#Pwd1234"})

        payload = {"items": [{"slug": "stainless-steel-minimal-chain-necklace", "quantity": 1}],
                   "origin_url": BASE_URL}
        r = s.post(f"{API}/checkout/session", json=payload)
        assert r.status_code == 200, r.text
        data = r.json()
        assert "stripe.com" in data["url"]

        orders = s.get(f"{API}/account/orders")
        assert orders.status_code == 200
        olist = orders.json()
        assert len(olist) >= 1
        assert olist[0]["session_id"] == data["session_id"]


class TestIndexes:
    def test_users_has_unique_email_index(self):
        """Indirect test via duplicate-email registration returning 400."""
        email = _unique_email()
        r1 = requests.post(f"{API}/auth/register",
                           json={"name": "I U", "email": email, "password": "Init#Pwd1234"})
        assert r1.status_code == 200
        r2 = requests.post(f"{API}/auth/register",
                          json={"name": "I U", "email": email, "password": "Init#Pwd1234"})
        assert r2.status_code == 400




class TestGoogleGISAuth:
    def test_google_gis_authentication_and_user_creation(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/google", json={"credential": "mock_session:gis_test_user@gmail.com:GIS User"})
        assert r.status_code == 200, r.text
        user = r.json()
        assert user["email"] == "gis_test_user@gmail.com"
        assert user["provider"] == "google"
        assert user["email_verified"] is True

        # Verify authenticated session with /auth/me
        me = s.get(f"{API}/auth/me")
        assert me.status_code == 200
        assert me.json()["email"] == "gis_test_user@gmail.com"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

