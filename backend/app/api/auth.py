from functools import cache
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings

SIGN_IN = "Sign in to do that."
bearer = HTTPBearer(auto_error=False)


def issuer() -> str:
    url = Settings().supabase_url.rstrip("/")
    if not url:
        raise HTTPException(503, detail="Sign-in isn't set up here.")
    return f"{url}/auth/v1"


@cache
def _keys_at(address: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{address}/.well-known/jwks.json", timeout=5)


def signing_keys(address: Annotated[str, Depends(issuer)]) -> jwt.PyJWKClient:
    return _keys_at(address)


def current_user(
    sent: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    address: Annotated[str, Depends(issuer)],
    keys: Annotated[jwt.PyJWKClient, Depends(signing_keys)],
) -> UUID:
    """Trusts a user ID only when Supabase signed it, for this project, and it hasn't expired."""
    if sent is None:
        raise HTTPException(401, detail=SIGN_IN)
    try:
        claims = jwt.decode(
            sent.credentials,
            keys.get_signing_key_from_jwt(sent.credentials).key,
            algorithms=["ES256"],
            audience="authenticated",
            issuer=address,
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
        return UUID(claims["sub"])
    except jwt.PyJWKClientConnectionError as error:
        raise HTTPException(503, detail="Sign-in can't be checked right now.") from error
    except (jwt.PyJWTError, ValueError) as error:
        raise HTTPException(401, detail="Your sign-in ended. Sign in again.") from error
