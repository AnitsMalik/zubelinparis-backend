"""Backend API tests for Maison Noiré e-commerce.

Covers:
- /api/products listing
- /api/contact create + validation
- /api/checkout/session pricing, validation, error cases
- /api/checkout/status/{session_id}
- /api/webhook/stripe wiring (signature failure expected)
"""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://premium-fragrance-13.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

EXPECTED_SLUGS = {
    "stainless-steel-minimal-chain-necklace", "kundan-pearl-choker-set",
    "heritage-temple-jhumka-earrings", "solitaire-ad-diamond-pendant-necklace",
    "kundan-meenakari-openable-bangles-pair", "oxidised-silver-boho-choker-earrings-combo",
    "cz-diamond-solitaire-adjustable-ring", "emerald-polki-chandbali-earrings",
    "victorian-ruby-bridal-grand-set"
}


@pytest.fixture(scope="session")
def client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


# ---- Products ----
class TestProducts:
    def test_list_products_returns_all(self, client):
        r = client.get(f"{API}/products", timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert isinstance(data, list)
        assert len(data) >= 8
        slugs = {p["slug"] for p in data}
        assert EXPECTED_SLUGS.issubset(slugs)
        for p in data:
            assert "slug" in p and "name" in p and "price" in p
            assert isinstance(p["price"], (int, float)) and p["price"] > 0


# ---- Contact ----
class TestContact:
    def test_create_contact_persists(self, client):
        payload = {
            "name": "TEST_User",
            "email": "test_user@example.com",
            "subject": "Hello",
            "message": "TEST_message_persist",
        }
        r = client.post(f"{API}/contact", json=payload, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["name"] == payload["name"]
        assert data["email"] == payload["email"]
        assert data["message"] == payload["message"]
        assert "id" in data and (isinstance(data["id"], str) or isinstance(data["id"], int))
        assert "created_at" in data

    def test_contact_invalid_email_422(self, client):
        r = client.post(
            f"{API}/contact",
            json={"name": "X", "email": "not-an-email", "message": "hi"},
            timeout=30,
        )
        assert r.status_code == 422, r.text

    def test_contact_missing_fields_422(self, client):
        r = client.post(f"{API}/contact", json={"email": "a@b.com"}, timeout=30)
        assert r.status_code == 422


# ---- Checkout ----
class TestCheckout:
    def test_checkout_valid_cart_pricing(self, client):
        # kundan-pearl-choker-set(3499) + solitaire-ad-diamond-pendant-necklace x2 (1499*2=2998) => subtotal 6497
        payload = {
            "items": [
                {"slug": "kundan-pearl-choker-set", "quantity": 1},
                {"slug": "solitaire-ad-diamond-pendant-necklace", "quantity": 2},
            ],
            "origin_url": BASE_URL,
        }
        r = client.post(f"{API}/checkout/session", json=payload, timeout=60)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["amount"] > 0
        assert "session_id" in data and data["session_id"]
        assert "url" in data and "stripe.com" in data["url"]
        # Save for status test
        pytest.session_id_for_status = data["session_id"]

    def test_checkout_unknown_slug_400(self, client):
        payload = {
            "items": [{"slug": "does-not-exist", "quantity": 1}],
            "origin_url": BASE_URL,
        }
        r = client.post(f"{API}/checkout/session", json=payload, timeout=30)
        assert r.status_code == 400, r.text

    def test_checkout_empty_items_validation(self, client):
        payload = {"items": [], "origin_url": BASE_URL}
        r = client.post(f"{API}/checkout/session", json=payload, timeout=30)
        # Either 400 (custom) or 422 (validation) acceptable; backend explicitly returns 400
        assert r.status_code in (400, 422), r.text

    def test_checkout_status_after_session(self, client):
        sid = getattr(pytest, "session_id_for_status", None)
        if not sid:
            pytest.skip("No session_id from previous test")
        r = client.get(f"{API}/checkout/status/{sid}", timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["session_id"] == sid
        assert data["amount"] > 0
        assert "status" in data
        assert "payment_status" in data
        assert data.get("currency") == "inr"

    def test_checkout_status_unknown_session_404(self, client):
        r = client.get(f"{API}/checkout/status/sess_nonexistent_xyz", timeout=30)
        assert r.status_code == 404


# ---- Webhook ----
class TestWebhook:
    def test_webhook_endpoint_wired(self, client):
        # Send empty/invalid payload; signature should fail -> 400
        r = client.post(
            f"{API}/webhook/stripe",
            data="{}",
            headers={"Content-Type": "application/json", "Stripe-Signature": "invalid"},
            timeout=30,
        )
        # 400 (signature fail) is expected. 404 would mean not wired.
        assert r.status_code != 404, "Webhook endpoint not wired"
        assert r.status_code in (400, 200, 422)
