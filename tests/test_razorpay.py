import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8000").rstrip("/")
API = f"{BASE_URL}/api"

class TestRazorpayEndpoints:
    def test_create_razorpay_order_empty_cart_400(self):
        r = requests.post(f"{API}/payment/razorpay/create-order", json={
            "items": [],
            "origin_url": "http://localhost:3000"
        })
        assert r.status_code == 400
        assert "empty" in r.text.lower()

    def test_create_razorpay_order_valid_cart(self):
        payload = {
            "items": [{"slug": "stainless-steel-minimal-chain-necklace", "quantity": 1}],
            "origin_url": "http://localhost:3000",
            "email": "customer@example.com",
            "address_details": {
                "full_name": "Priya Sharma",
                "line1": "45 Park Street",
                "city": "Mumbai",
                "postal_code": "400001",
                "country": "India",
                "phone": "+919876543210"
            }
        }
        r = requests.post(f"{API}/payment/razorpay/create-order", json=payload)
        assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
        data = r.json()
        assert data.get("ok") is True
        assert "session_id" in data
        assert "razorpay_order_id" in data
        assert data.get("amount") > 0
        assert data.get("currency") == "INR"

    def test_verify_razorpay_payment_invalid_session_404(self):
        r = requests.post(f"{API}/payment/razorpay/verify", json={
            "session_id": "sess_nonexistent_xyz",
            "razorpay_order_id": "order_123",
            "razorpay_payment_id": "pay_123",
            "razorpay_signature": "test_sig_123"
        })
        assert r.status_code == 404

    def test_create_and_verify_razorpay_flow(self):
        # 1. Create order
        create_res = requests.post(f"{API}/payment/razorpay/create-order", json={
            "items": [{"slug": "stainless-steel-minimal-chain-necklace", "quantity": 1}],
            "origin_url": "http://localhost:3000"
        })
        assert create_res.status_code == 200
        data = create_res.json()
        session_id = data["session_id"]
        order_id = data["razorpay_order_id"]

        # 2. Verify payment (using test signature prefix)
        verify_res = requests.post(f"{API}/payment/razorpay/verify", json={
            "session_id": session_id,
            "razorpay_order_id": order_id,
            "razorpay_payment_id": "pay_test_998877",
            "razorpay_signature": "test_sig_998877"
        })
        assert verify_res.status_code == 200
        vdata = verify_res.json()
        assert vdata.get("ok") is True
        assert vdata.get("payment_status") == "paid"

        # 3. Check status via checkout status endpoint
        status_res = requests.get(f"{API}/checkout/status/{session_id}")
        assert status_res.status_code == 200
        sdata = status_res.json()
        assert sdata.get("payment_status") == "paid"
        assert sdata.get("status") == "completed"
