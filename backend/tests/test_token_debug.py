"""Debug test to check token generation."""
import time
import jwt
import os

TEST_JWT_SECRET = "tests-only-signing-key-not-for-production"
os.environ["JWT_SECRET_KEY"] = TEST_JWT_SECRET

# Simulate what the test does
token = jwt.encode(
    {
        "sub": "1",
        "role": "customer",
        "exp": int(time.time()) + 300,
    },
    TEST_JWT_SECRET,
    algorithm="HS256",
)

print(f"Token: {token}")
print(f"Token type: {type(token)}")

# Try to decode it
decoded = jwt.decode(token, TEST_JWT_SECRET, algorithms=["HS256"])
print(f"Decoded: {decoded}")
