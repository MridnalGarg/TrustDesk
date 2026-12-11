import uuid

from app.core.security import (
    create_access_token,
    decode_access_token,
)

user_id = uuid.uuid4()
tenant_id = uuid.uuid4()

token = create_access_token(
    user_id=user_id,
    tenant_id=tenant_id,
    role="owner",
)

payload = decode_access_token(token)

assert payload["sub"] == str(user_id)
assert payload["tenant_id"] == str(tenant_id)
assert payload["role"] == "owner"

print("JWT tests passed.")