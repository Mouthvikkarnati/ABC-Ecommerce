"""Create a local test user and save its login token without displaying it."""

import json
import time

import httpx


BASE_URL = "http://127.0.0.1:8000"
register_payload = {
    "name": "Test Customer",
    "email": f"testcustomer{int(time.time())}@example.com",
    "password": "TestPass123!",
    "mobile": f"{9870000000 + int(time.time()) % 10000}",
}

with httpx.Client(timeout=10.0) as client:
    print("Registering a local test user...")
    response = client.post(
        f"{BASE_URL}/api/auth/register",
        json=register_payload,
    )
    if response.status_code != 201:
        print("Registration failed:", response.status_code)
        print(json.dumps(response.json(), indent=2))
        raise SystemExit(1)

    login_payload = {
        "username": register_payload["email"],
        "password": register_payload["password"],
    }
    response = client.post(f"{BASE_URL}/api/auth/login", data=login_payload)
    if response.status_code != 200 or "access_token" not in response.json():
        print("Login failed:", response.status_code)
        print(json.dumps(response.json(), indent=2))
        raise SystemExit(1)

    with open("token.txt", "w", encoding="utf-8") as token_file:
        token_file.write(response.json()["access_token"])

print(f"Token saved to token.txt for {register_payload['email']}; value not displayed.")
