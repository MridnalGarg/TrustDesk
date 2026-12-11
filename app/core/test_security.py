
from app.core.security import (
    hash_password,
    verify_password,
)

password = "TrustDesk-Test-Password-123!"

hashed = hash_password(password)

assert hashed != password
assert verify_password(password, hashed)
assert not verify_password("Wrong-Password", hashed)

print("Password hashing tests passed.")
