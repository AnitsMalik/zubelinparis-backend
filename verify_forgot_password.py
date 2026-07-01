import httpx
import asyncio
import json

async def test_forgot_password():
    url = "http://127.0.0.1:8000/api/auth/forgot-password"
    payload = {
        "email": "doesnotexist@example.com"
    }
    
    print(f"MOCK FORGOT PASSWORD: Sending request to {url}...")
    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, timeout=10)
            
        print(f"STATUS CODE: {r.status_code}")
        try:
            print(f"RESPONSE BODY: {json.dumps(r.json(), indent=2)}")
        except Exception as e:
            print(f"RESPONSE RAW: {r.text}")
            
    except Exception as e:
        print(f"\nNETWORK ERROR: Could not reach the backend at {url}.")
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_forgot_password())
