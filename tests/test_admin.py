"""Admin API tests for Maison Noiré.

Covers:
- Admin metrics API
- Admin CRM customers API
- Admin orders API
- Admin products CRUD (POST/PUT/DELETE)
"""
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8000").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@zubelin.com")
ADMIN_PASS = os.environ.get("ADMIN_PASSWORD", "Zubelin#2026")

def _unique_email() -> str:
    return f"customer_{uuid.uuid4().hex[:10]}@example.com"

@pytest.fixture(scope="module")
def admin_session():
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASS})
    assert r.status_code == 200, f"Admin login failed: {r.text}"
    return s

@pytest.fixture(scope="module")
def customer_session():
    s = requests.Session()
    email = _unique_email()
    password = "Customer#12345"
    r = s.post(f"{API}/auth/register", json={"name": "Test Customer", "email": email, "password": password})
    assert r.status_code == 200, f"Customer registration failed: {r.text}"
    return s

@pytest.fixture(scope="module")
def guest_session():
    return requests.Session()


class TestAdminAuthRestriction:
    def test_metrics_requires_admin(self, guest_session, customer_session):
        # Guest gets 401
        r1 = guest_session.get(f"{API}/admin/metrics")
        assert r1.status_code == 401

        # Customer gets 403
        r2 = customer_session.get(f"{API}/admin/metrics")
        assert r2.status_code == 403

    def test_customers_requires_admin(self, guest_session, customer_session):
        r1 = guest_session.get(f"{API}/admin/customers")
        assert r1.status_code == 401

        r2 = customer_session.get(f"{API}/admin/customers")
        assert r2.status_code == 403

    def test_orders_requires_admin(self, guest_session, customer_session):
        r1 = guest_session.get(f"{API}/admin/orders")
        assert r1.status_code == 401

        r2 = customer_session.get(f"{API}/admin/orders")
        assert r2.status_code == 403


class TestAdminEndpoints:
    def test_get_metrics(self, admin_session):
        r = admin_session.get(f"{API}/admin/metrics")
        assert r.status_code == 200
        data = r.json()
        assert "kpis" in data
        assert "trends" in data
        kpis = data["kpis"]
        assert "revenue_today" in kpis
        assert "revenue_month" in kpis
        assert "revenue_year" in kpis
        assert "orders" in kpis
        assert "total_products" in kpis

    def test_get_customers(self, admin_session):
        r = admin_session.get(f"{API}/admin/customers")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        if len(data) > 0:
            c = data[0]
            assert "user_id" in c
            assert "name" in c
            assert "email" in c
            assert "vip_tier" in c

    def test_get_orders(self, admin_session):
        r = admin_session.get(f"{API}/admin/orders")
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)


class TestAdminProductsCRUD:
    def test_crud_lifecycle(self, admin_session):
        slug = f"test-fragrance-{uuid.uuid4().hex[:6]}"
        payload = {
            "slug": slug,
            "name": "Test Luxury Fragrance",
            "tagline": "A temporal mist of testing.",
            "price": 350.00,
            "volume": "100ml Eau de Parfum",
            "family": "Woody",
            "intensity": "Intense",
            "season": "Autumn",
            "notes": {
                "top": ["Bergamot", "Cedar"],
                "heart": ["Patchouli", "Rose"],
                "base": ["Oud", "Musk"]
            },
            "description": "This is a test product description.",
            "image": "https://images.pexels.com/photos/12345/pexels-photo-12345.jpeg",
            "images": [
                "https://images.pexels.com/photos/12345/pexels-photo-12345-g1.jpeg",
                "https://images.pexels.com/photos/12345/pexels-photo-12345-g2.jpeg"
            ],
            "accent": "#D4AF37",
            "edition": "Test Edition",
            "details": {
                "sku": f"TST-{slug.upper()}",
                "barcode": "1234567890123",
                "category": "Fragrances",
                "brand": "Maison Noiré",
                "collection_name": "Test Collection",
                "bottle_size": "100ml",
                "stock": "25",
                "weight": "450g",
                "longevity": "12+ Hours",
                "projection": "Strong",
                "featured": True,
                "status": "Active"
            }
        }

        # 1. Create Product
        r_create = admin_session.post(f"{API}/admin/products", json=payload)
        assert r_create.status_code == 200, r_create.text
        created_prod = r_create.json()
        assert created_prod["slug"] == slug
        assert created_prod["details"]["sku"] == payload["details"]["sku"]

        # Verify public visibility
        r_get = admin_session.get(f"{API}/products/{slug}")
        assert r_get.status_code == 200
        get_prod = r_get.json()
        assert get_prod["name"] == "Test Luxury Fragrance"
        assert get_prod["details"]["sku"] == payload["details"]["sku"]

        # 2. Update Product
        payload["name"] = "Test Luxury Fragrance Updated"
        payload["details"]["stock"] = "30"
        r_update = admin_session.put(f"{API}/admin/products/{slug}", json=payload)
        assert r_update.status_code == 200, r_update.text
        updated_prod = r_update.json()
        assert updated_prod["name"] == "Test Luxury Fragrance Updated"
        assert updated_prod["details"]["stock"] == "30"

        # 3. Delete Product
        r_delete = admin_session.delete(f"{API}/admin/products/{slug}")
        assert r_delete.status_code == 200
        assert r_delete.json()["ok"] is True

        # Verify not found anymore
        r_get_del = admin_session.get(f"{API}/products/{slug}")
        assert r_get_del.status_code == 404
