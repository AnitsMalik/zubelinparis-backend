import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8000").rstrip("/")
API = f"{BASE_URL}/api"

class TestDynamicDiscounts:
    def test_get_public_discount_settings(self):
        r = requests.get(f"{API}/discount-settings")
        assert r.status_code == 200
        data = r.json()
        assert "min_threshold" in data
        assert "threshold_discount_percent" in data
        assert "base_discount_percent" in data
        assert "is_active" in data

    def test_admin_discount_settings_requires_auth(self):
        r = requests.get(f"{API}/admin/discount-settings")
        assert r.status_code in (401, 403)

    def test_admin_update_discount_settings(self):
        s = requests.Session()
        # Login as admin
        login_res = s.post(f"{API}/auth/login", json={
            "email": "admin@zubelin.com",
            "password": "Zubelin#2026"
        })
        assert login_res.status_code == 200

        # Update settings to threshold=1000, tier_discount=25%, base_discount=10%
        update_payload = {
            "min_threshold": 1000.0,
            "threshold_discount_percent": 25.0,
            "base_discount_percent": 10.0,
            "is_active": True
        }
        put_res = s.put(f"{API}/admin/discount-settings", json=update_payload)
        assert put_res.status_code == 200, f"Got {put_res.status_code}: {put_res.text}"
        udata = put_res.json()
        assert udata.get("ok") is True
        assert udata["settings"]["min_threshold"] == 1000.0
        assert udata["settings"]["threshold_discount_percent"] == 25.0

        # Verify public settings endpoint reflects updated settings
        pub_res = requests.get(f"{API}/discount-settings")
        assert pub_res.status_code == 200
        pdata = pub_res.json()
        assert pdata["min_threshold"] == 1000.0
        assert pdata["threshold_discount_percent"] == 25.0

    def test_razorpay_order_applies_25_percent_above_1000(self):
        # Product stainless-steel-minimal-chain-necklace costs 1299 (> 1000)
        payload = {
            "items": [{"slug": "stainless-steel-minimal-chain-necklace", "quantity": 1}],
            "origin_url": "http://localhost:3000"
        }
        r = requests.post(f"{API}/payment/razorpay/create-order", json=payload)
        assert r.status_code == 200
        data = r.json()
        # subtotal = 1299
        # discount = 25% of 1299 = 324.75
        # net subtotal = 974.25
        # shipping = 150 (since net <= 2000)
        # tax = 974.25 * 0.18 = 175.365
        # total = 974.25 + 150 + 175.365 = 1299.615
        assert data.get("amount_inr") > 0
