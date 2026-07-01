import httpx
import asyncio
import json

async def test_signup():
    url = "http://127.0.0.1:8000/api/auth/register"
    payload = {
        "name": "Integration Test",
        "email": "verify_signup@example.com",
        "password": "Password123"
    }
    
    print(f"MOCK SIGNUP: Sending request to {url}...")
    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, timeout=10)
            
        print(f"STATUS CODE: {r.status_code}")
        try:
            print(f"RESPONSE BODY: {json.dumps(r.json(), indent=2)}")
        except:
            print(f"RESPONSE RAW: {r.text}")
            
        if r.status_code == 200:
            print("\nSUCCESS: Signup API is working perfectly.")
        elif r.status_code == 500:
            print("\nCRASH: The backend encountered an unhandled exception.")
        else:
            print(f"\nFAILED: The API returned an error.")
            
    except Exception as e:
        print(f"\nNETWORK ERROR: Could not reach the backend at {url}.")
        print(f"Error: {e}")
        print("\nIs your uvicorn server running?")

if __name__ == "__main__":
    asyncio.run(test_signup())
