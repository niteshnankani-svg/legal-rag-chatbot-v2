"""Check the login wristband (a Supabase access token) on each request (D50).

Off on the Mac for testing (AUTH_ENABLED unset); on in the cloud.
Supabase signs tokens with a private key (ECC P-256); we verify them with its
public keys from the project's JWKS address, so no secret is stored here.
"""
import os
from functools import lru_cache

import jwt
from fastapi import Header, HTTPException


def auth_enabled() -> bool:
    """True when login is required (AUTH_ENABLED=true in the environment)."""
    return os.environ.get("AUTH_ENABLED", "false").lower() == "true"


@lru_cache
def _issuer() -> str:
    """Who issues the wristbands: our Supabase project's login service."""
    return os.environ["SUPABASE_URL"].rstrip("/") + "/auth/v1"


@lru_cache
def _public_keys() -> jwt.PyJWKClient:
    """Downloads (and remembers) Supabase's public checkers."""
    return jwt.PyJWKClient(_issuer() + "/.well-known/jwks.json")


def current_user(authorization: str | None = Header(default=None)) -> str | None:
    """The signed-in user's id, or None when login is switched off."""
    if not auth_enabled():
        return None
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please sign in.")
    token = authorization.removeprefix("Bearer ")
    try:
        key = _public_keys().get_signing_key_from_jwt(token)
        claims = jwt.decode(token, key.key, algorithms=["ES256"],
                            audience="authenticated", issuer=_issuer())
    except jwt.PyJWTError as error:
        raise HTTPException(
            status_code=401, detail="Please sign in again.") from error
    return claims["sub"]
